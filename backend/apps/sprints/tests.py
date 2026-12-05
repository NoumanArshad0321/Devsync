"""
Sprint + AI planner tests (Phase 5).

The risk-with-sprint test is hand-computed: a sprint with 4 tasks,
1 completed, deviates 1 - 1/4 = 0.75, which adds 15 x 0.75 = 11.25
points over the same project with no sprint (whose deviation is 0).
"""
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    create_user,
    make_org_team,
)
from apps.intelligence.risk import compute_components
from apps.tasks.models import Task

from .models import Sprint, SprintPlan


def _task(project, title, status, assignee, est=4, due=None, reporter=None):
    return Task.objects.create(
        project=project, title=title, status=status, assignee=assignee,
        estimated_hours=Decimal(str(est)), due_date=due, reporter=reporter,
    )


class SprintCrudTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        self.client = auth_client(self.manager)

    def test_create_sprint_and_report(self):
        response = self.client.post(
            f"/api/v1/projects/{self.project.id}/sprints/",
            {"name": "Sprint 1", "goal": "Ship it",
             "start_date": str(date.today()),
             "end_date": str(date.today() + timedelta(days=14))},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        sprint_id = response.data["id"]
        task = _task(self.project, "Do a thing", "todo", self.dev, reporter=self.manager)
        added = self.client.post(
            f"/api/v1/sprints/{sprint_id}/tasks/", {"task_id": task.id}, format="json"
        )
        self.assertEqual(added.status_code, 201, added.data)
        # Adding the same task twice is rejected.
        again = self.client.post(
            f"/api/v1/sprints/{sprint_id}/tasks/", {"task_id": task.id}, format="json"
        )
        self.assertEqual(again.status_code, 400)
        report = self.client.get(f"/api/v1/sprints/{sprint_id}/report/")
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.data["total_tasks"], 1)
        self.assertEqual(report.data["pending_tasks"], 1)
        self.assertEqual(report.data["progress_percent"], 0)
        removed = self.client.delete(f"/api/v1/sprints/{sprint_id}/tasks/{task.id}/")
        self.assertEqual(removed.status_code, 204)

    def test_only_one_active_sprint(self):
        Sprint.objects.create(
            project=self.project, name="Active", status="active",
            start_date=date.today(), end_date=date.today() + timedelta(days=7),
        )
        response = self.client.post(
            f"/api/v1/projects/{self.project.id}/sprints/",
            {"name": "Second active", "status": "active"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_developer_cannot_create_sprint(self):
        response = auth_client(self.dev).post(
            f"/api/v1/projects/{self.project.id}/sprints/",
            {"name": "Sneaky"}, format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_risk_uses_real_sprint_deviation(self):
        """Same project, before and after a sprint: the score must move
        by exactly the sprint factor (15 x 0.75 = 11.25 -> +11)."""
        for i in range(4):
            _task(self.project, f"Task {i}", "todo" if i else "completed",
                  self.dev, due=date.today() + timedelta(days=7), reporter=self.manager)
        before = compute_components(self.project)["sprint"]["ratio"]
        self.assertEqual(before, 0.0)
        response = self.client.post(f"/api/v1/projects/{self.project.id}/risk/analyze/")
        score_before = response.data["score"]
        sprint = Sprint.objects.create(
            project=self.project, name="S1", status="active",
            start_date=date.today(), end_date=date.today() + timedelta(days=14),
        )
        for task in self.project.tasks.all():
            sprint.sprint_tasks.create(task=task)
        components = compute_components(self.project)
        self.assertEqual(components["sprint"]["ratio"], 0.75)
        response = self.client.post(f"/api/v1/projects/{self.project.id}/risk/analyze/")
        # 15 x 0.75 = 11.25 points; the rest of the project is unchanged.
        self.assertEqual(response.data["score"], score_before + 11)


class PlannerTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.dev2 = create_user("dev2")
        from apps.common.test_helpers import add_org_member

        add_org_member(self.org, self.dev2, "developer")
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        add_project_member(self.project, self.dev2, "developer")
        self.client = auth_client(self.manager)
        self.t1 = _task(self.project, "Fix login bug", "todo", None, est=5,
                        due=date.today() + timedelta(days=3), reporter=self.manager)
        self.t2 = _task(self.project, "Write docs", "backlog", None, est=3,
                        due=date.today() + timedelta(days=10), reporter=self.manager)

    def test_fallback_when_gemini_has_no_key(self):
        """No API key -> rule-based plan, honestly labelled "rule"."""
        response = self.client.post(
            f"/api/v1/projects/{self.project.id}/sprints/plan-ai/",
            {"duration_days": 14, "goals": "Ship the fixes"}, format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["source"], "rule")
        plan = response.data["plan_json"]
        self.assertEqual(len(plan["assignments"]), 2)
        # Approving the draft creates the sprint and assigns the tasks.
        approved = self.client.post(
            f"/api/v1/sprint-plans/{response.data['id']}/approve/",
            {"name": "Sprint from plan"}, format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(approved.data["status"], "approved")
        sprint = Sprint.objects.get(pk=approved.data["sprint"])
        self.assertEqual(sprint.sprint_tasks.count(), 2)
        self.assertEqual(sprint.status, "planned")
        self.assertIsNotNone(Task.objects.get(pk=self.t1.id).assignee_id)

    def test_gemini_plan_is_validated(self):
        """A Gemini answer naming a task that does not exist is dropped,
        not turned into a plan item. The rest survives."""
        fake = {
            "candidates": [{
                "content": {"parts": [{"text": (
                    '{"objectives": ["Ship it"], "assignments": ['
                    '{"task_id": 9999, "developer_id": %d, "estimated_hours": 5}, '
                    '{"task_id": %d, "developer_id": %d, "estimated_hours": 5}], '
                    '"blockers": []}'
                    % (self.dev.id, self.t1.id, self.dev.id)
                )}]}
            }]
        }

        class FakeResponse:
            status_code = 200

            def json(self):
                return fake

        with patch("apps.sprints.planner.requests.post", return_value=FakeResponse()), \
             patch("apps.sprints.planner.settings") as mock_settings:
            mock_settings.GEMINI_API_KEY = "fake-key-for-test"
            mock_settings.GEMINI_MODEL = "gemini-test"
            response = self.client.post(
                f"/api/v1/projects/{self.project.id}/sprints/plan-ai/",
                {"duration_days": 7}, format="json",
            )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["source"], "ai")
        plan = response.data["plan_json"]
        self.assertEqual(len(plan["assignments"]), 1)
        self.assertEqual(plan["assignments"][0]["task_id"], self.t1.id)
        self.assertEqual(len(plan["dropped"]), 1)
        self.assertEqual(plan["dropped"][0]["task_id"], 9999)

    def test_over_capacity_assignment_is_dropped(self):
        """Gemini assigning a 100-hour task to a developer is dropped."""
        fake = {
            "candidates": [{
                "content": {"parts": [{"text": (
                    '{"objectives": [], "assignments": ['
                    '{"task_id": %d, "developer_id": %d, "estimated_hours": 100}], '
                    '"blockers": []}' % (self.t1.id, self.dev.id)
                )}]}
            }]
        }

        class FakeResponse:
            status_code = 200

            def json(self):
                return fake

        with patch("apps.sprints.planner.requests.post", return_value=FakeResponse()), \
             patch("apps.sprints.planner.settings") as mock_settings:
            mock_settings.GEMINI_API_KEY = "fake-key-for-test"
            mock_settings.GEMINI_MODEL = "gemini-test"
            response = self.client.post(
                f"/api/v1/projects/{self.project.id}/sprints/plan-ai/",
                {"duration_days": 7}, format="json",
            )
        plan = response.data["plan_json"]
        self.assertEqual(plan["assignments"], [])
        self.assertEqual(len(plan["dropped"]), 1)

    def test_developer_cannot_plan_or_approve(self):
        response = auth_client(self.dev).post(
            f"/api/v1/projects/{self.project.id}/sprints/plan-ai/",
            {"duration_days": 7}, format="json",
        )
        self.assertEqual(response.status_code, 403)
        plan = SprintPlan.objects.create(
            project=self.project, goals="", duration_days=7, source="rule",
            plan_json={"assignments": []}, created_by=self.manager,
        )
        denied = auth_client(self.dev).post(f"/api/v1/sprint-plans/{plan.id}/approve/", {}, format="json")
        self.assertEqual(denied.status_code, 403)
