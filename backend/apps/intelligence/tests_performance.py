"""
Phase 6 performance tests.

These prove the hot paths do a BOUNDED number of queries: adding
more tasks must not add more queries. A test that only checks an
exact count would break whenever an unrelated query is added, so
these tests compare the count before and after doubling the data —
the count must stay the same.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    make_org_team,
)
from apps.intelligence.risk import compute_components
from apps.sprints.models import Sprint, SprintTask
from apps.tasks.models import Task


def _select_count(context):
    return sum(1 for q in context if q["sql"].lstrip().upper().startswith("SELECT"))


def _make_tasks(project, reporter, assignee, count, start=0):
    today = date.today()
    tasks = []
    for i in range(start, start + count):
        tasks.append(Task(
            project=project, title=f"Task {i}",
            status="completed" if i % 4 == 0 else "todo",
            assignee=assignee, estimated_hours=Decimal("4"),
            due_date=today + timedelta(days=7), reporter=reporter,
        ))
    Task.objects.bulk_create(tasks)


class ProgressEndpointTests(TestCase):
    """GET /projects/{id}/progress/ — one aggregate query for the
    counts, so the query count does not grow with the task list."""

    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        self.client = auth_client(self.manager)

    def _selects_for_progress(self):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(
                f"/api/v1/projects/{self.project.id}/progress/"
            )
        self.assertEqual(response.status_code, 200)
        return _select_count(ctx)

    def test_progress_query_count_is_bounded(self):
        _make_tasks(self.project, self.manager, self.dev, 20)
        first = self._selects_for_progress()
        _make_tasks(self.project, self.manager, self.dev, 20, start=20)
        second = self._selects_for_progress()
        self.assertEqual(first, second)
        # And it is small in absolute terms (project lookup + 1 aggregate).
        self.assertLessEqual(first, 4)


class RiskEngineQueryTests(TestCase):
    """Risk analysis — the workload part used to run one query per
    developer (N+1). It now fetches all developers in one query."""

    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")

    def _selects_for_components(self):
        with CaptureQueriesContext(connection) as ctx:
            compute_components(self.project)
        return _select_count(ctx)

    def test_risk_query_count_is_bounded_by_developers(self):
        _make_tasks(self.project, self.manager, self.dev, 10)
        first = self._selects_for_components()
        # Add a second and third developer with open tasks: the
        # workload factor must not add one query per developer.
        from apps.common.test_helpers import add_org_member, create_user

        for name in ("dev2", "dev3"):
            user = create_user(name)
            add_org_member(self.org, user, "developer")
            add_project_member(self.project, user, "developer")
            _make_tasks(self.project, self.manager, user, 5, start=100)
        second = self._selects_for_components()
        # At most the one extra user-fetch query, however many
        # developers are added — never one per developer.
        self.assertLessEqual(second - first, 1)


class SprintCountTests(TestCase):
    """Sprint.task_counts() — total + completed in one query."""

    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        self.sprint = Sprint.objects.create(
            project=self.project, name="Sprint 1", status="active",
            created_by=self.manager,
        )
        _make_tasks(self.project, self.manager, self.dev, 6)
        for task in Task.objects.filter(project=self.project):
            SprintTask.objects.create(sprint=self.sprint, task=task)

    def test_task_counts_is_one_query(self):
        with self.assertNumQueries(1):
            total, done = self.sprint.task_counts()
        self.assertEqual(total, 6)
        self.assertEqual(done, 2)  # every 4th task is completed
