"""
Contribution analytics tests (Phase 5).

The numbers come from real rows. The response also carries the
"contribution indicators, not a productivity score" note — and
there is deliberately no productivity % anywhere in it.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    make_org_team,
)
from apps.github_integration.models import TaskGitHubLink
from apps.tasks.models import Task, TimeEntry


class ContributionTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        self.client = auth_client(self.manager)
        yesterday = date.today() - timedelta(days=1)
        next_week = date.today() + timedelta(days=7)
        self.done_on_time = Task.objects.create(
            project=self.project, title="Done on time", status="completed",
            assignee=self.dev, reporter=self.manager, estimated_hours=Decimal("5"),
            due_date=next_week,
        )
        # Completed AFTER its due date: delayed.
        self.done_late = Task.objects.create(
            project=self.project, title="Done late", status="completed",
            assignee=self.dev, reporter=self.manager, estimated_hours=Decimal("4"),
            due_date=yesterday,
        )
        self.done_late.completed_at = self.done_late.completed_at  # set by save()
        self.open_task = Task.objects.create(
            project=self.project, title="Still open", status="in_progress",
            assignee=self.dev, reporter=self.manager, estimated_hours=Decimal("6"),
            due_date=next_week,
        )
        TimeEntry.objects.create(task=self.done_on_time, user=self.dev, hours=Decimal("4.5"))
        TaskGitHubLink.objects.create(
            task=self.done_on_time, kind="pr", number=3,
            url="https://github.com/acme/demo/pull/3", title="Done on time",
            state="merged", created_by=self.manager,
        )

    def test_contribution_counts_and_note(self):
        response = self.client.get(
            f"/api/v1/projects/{self.project.id}/analytics/contributions/"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("not a productivity score", response.data["note"])
        self.assertNotIn("productivity_percent", response.data)
        row = response.data["results"][1] if response.data["results"][0]["username"] == "manager" else response.data["results"][0]
        self.assertEqual(row["username"], "developer")
        self.assertEqual(row["tasks_completed"], 2)
        self.assertEqual(row["tasks_pending"], 1)
        self.assertEqual(row["tasks_delayed"], 1)  # the late one only
        self.assertEqual(row["prs_linked"], 1)
        self.assertEqual(row["prs_merged"], 1)
        self.assertEqual(row["estimated_hours"], 15.0)
        self.assertEqual(row["actual_hours"], 4.5)

    def test_developer_filter_and_date_filter(self):
        response = self.client.get(
            f"/api/v1/projects/{self.project.id}/analytics/contributions/?developer={self.dev.id}"
        )
        self.assertEqual(len(response.data["results"]), 1)
        # A date range in the far future excludes the completed work.
        response = self.client.get(
            f"/api/v1/projects/{self.project.id}/analytics/contributions/"
            f"?from={date.today() + timedelta(days=30)}"
        )
        dev_row = [r for r in response.data["results"] if r["username"] == "developer"][0]
        self.assertEqual(dev_row["tasks_completed"], 0)

    def test_developer_can_view_own_analytics(self):
        response = auth_client(self.dev).get(
            f"/api/v1/projects/{self.project.id}/analytics/contributions/"
        )
        self.assertEqual(response.status_code, 200)
