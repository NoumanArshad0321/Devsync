"""Task, dependency, time-entry, subtask and comment tests (Phase 2)."""
from django.test import TestCase

from apps.common.models import ActivityLog
from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    create_user,
    make_org_team,
)
from apps.tasks.models import Task, TimeEntry


class TaskTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev1 = make_org_team()
        self.dev2 = create_user("developer2")
        from apps.common.test_helpers import add_org_member

        add_org_member(self.org, self.dev2, "developer")
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev1, "developer")
        add_project_member(self.project, self.dev2, "developer")
        self.task = Task.objects.create(
            project=self.project, title="Build login", status="todo",
            assignee=self.dev1, reporter=self.manager, estimated_hours=8,
        )

    def _task_url(self):
        return f"/api/v1/projects/{self.project.id}/tasks/"

    def test_manager_creates_task(self):
        client = auth_client(self.manager)
        response = client.post(self._task_url(), {
            "title": "Build dashboard", "status": "todo",
            "priority": "high", "assignee": self.dev1.id, "estimated_hours": 5,
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["reporter_username"], "manager")
        self.assertEqual(response.data["actual_hours"], "0.00")

    def test_developer_cannot_create_task(self):
        client = auth_client(self.dev1)
        response = client.post(self._task_url(), {"title": "Sneaky task"})
        self.assertEqual(response.status_code, 403)

    def test_task_visible_only_to_project_members(self):
        stranger = create_user("stranger")
        client = auth_client(stranger)
        response = client.get(f"/api/v1/tasks/{self.task.id}/")
        self.assertEqual(response.status_code, 404)

    def test_assignee_can_change_status_via_status_endpoint(self):
        client = auth_client(self.dev1)
        response = client.patch(f"/api/v1/tasks/{self.task.id}/status/", {"status": "in_progress"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "in_progress")

    def test_assignee_cannot_change_title(self):
        client = auth_client(self.dev1)
        response = client.patch(f"/api/v1/tasks/{self.task.id}/", {"title": "Hijacked title"})
        self.assertEqual(response.status_code, 403)

    def test_non_assignee_developer_cannot_change_status(self):
        client = auth_client(self.dev2)
        response = client.patch(f"/api/v1/tasks/{self.task.id}/status/", {"status": "completed"})
        self.assertEqual(response.status_code, 403)

    def test_manager_can_change_status(self):
        client = auth_client(self.manager)
        response = client.patch(f"/api/v1/tasks/{self.task.id}/status/", {"status": "blocked"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "blocked")

    def test_completed_task_sets_completed_at(self):
        client = auth_client(self.manager)
        response = client.patch(f"/api/v1/tasks/{self.task.id}/status/", {"status": "completed"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.data["completed_at"])

    def test_dependency_cycle_is_rejected(self):
        other = Task.objects.create(
            project=self.project, title="Build API", status="todo", reporter=self.manager
        )
        client = auth_client(self.manager)
        # A depends on B — fine.
        response = client.post(f"/api/v1/tasks/{self.task.id}/dependencies/", {
            "depends_on_task": other.id, "type": "blocks",
        })
        self.assertEqual(response.status_code, 201)
        # B depends on A — that would close the loop, must fail.
        response = client.post(f"/api/v1/tasks/{other.id}/dependencies/", {
            "depends_on_task": self.task.id, "type": "blocks",
        })
        self.assertEqual(response.status_code, 400)

    def test_dependency_to_other_project_is_rejected(self):
        other_project = create_project(self.org, self.manager, name="Other Project")
        foreign = Task.objects.create(
            project=other_project, title="Foreign task", reporter=self.manager
        )
        client = auth_client(self.manager)
        response = client.post(f"/api/v1/tasks/{self.task.id}/dependencies/", {
            "depends_on_task": foreign.id, "type": "blocks",
        })
        self.assertEqual(response.status_code, 400)

    def test_actual_hours_aggregate_from_time_entries(self):
        client = auth_client(self.dev1)
        for hours in ("2.50", "1.50"):
            response = client.post(f"/api/v1/tasks/{self.task.id}/time/", {
                "hours": hours, "note": "work",
            })
            self.assertEqual(response.status_code, 201)
        self.task.refresh_from_db()
        self.assertEqual(str(self.task.actual_hours), "4.00")
        # Deleting the 2.50h entry recomputes the total to 1.50h.
        entry = TimeEntry.objects.get(task=self.task, hours="2.50")
        response = client.delete(f"/api/v1/tasks/{self.task.id}/time/{entry.id}/")
        self.assertEqual(response.status_code, 204)
        self.task.refresh_from_db()
        self.assertEqual(str(self.task.actual_hours), "1.50")

    def test_time_entry_by_non_assignee_is_403(self):
        client = auth_client(self.dev2)
        response = client.post(f"/api/v1/tasks/{self.task.id}/time/", {"hours": "1.00"})
        self.assertEqual(response.status_code, 403)

    def test_time_entry_zero_hours_is_400(self):
        client = auth_client(self.dev1)
        response = client.post(f"/api/v1/tasks/{self.task.id}/time/", {"hours": "0"})
        self.assertEqual(response.status_code, 400)

    def test_subtask_create_by_assignee(self):
        client = auth_client(self.dev1)
        response = client.post(f"/api/v1/tasks/{self.task.id}/subtasks/", {"title": "Write tests"})
        self.assertEqual(response.status_code, 201)

    def test_comment_create_by_member(self):
        client = auth_client(self.dev2)
        response = client.post(f"/api/v1/tasks/{self.task.id}/comments/", {
            "body": "Started on this.", "mentions": [self.dev1.id],
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["author_username"], "developer2")

    def test_activity_log_created_on_task_create(self):
        client = auth_client(self.manager)
        client.post(self._task_url(), {"title": "Logged task", "status": "todo"})
        self.assertTrue(
            ActivityLog.objects.filter(action="task.created", project=self.project).exists()
        )

    def test_task_list_filter_by_status(self):
        client = auth_client(self.manager)
        response = client.get(self._task_url() + "?status=todo")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        response = client.get(self._task_url() + "?status=completed")
        self.assertEqual(len(response.data["results"]), 0)
