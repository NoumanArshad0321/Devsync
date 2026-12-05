"""
Notification tests (Phase 5).

Notifications are created by the actions themselves: assigning a
task notifies the assignee, @mentioning someone in a comment
notifies them. The list is per-user only, and read / read-all work.
"""
from django.core.management import call_command
from django.test import TestCase

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    make_org_team,
)
from apps.tasks.models import Task

from .models import Notification


class NotificationTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        self.manager_client = auth_client(self.manager)
        self.dev_client = auth_client(self.dev)

    def test_task_assignment_notifies_assignee(self):
        response = self.manager_client.post(
            f"/api/v1/projects/{self.project.id}/tasks/",
            {"title": "New task", "assignee": self.dev.id}, format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        notes = Notification.objects.filter(user=self.dev, type="task_assigned")
        self.assertEqual(notes.count(), 1)
        self.assertIn("New task", notes.first().title)
        # The manager did not notify themselves.
        self.assertEqual(Notification.objects.filter(user=self.manager).count(), 0)

    def test_comment_mention_notifies_mentioned_user(self):
        task = Task.objects.create(
            project=self.project, title="A task", status="todo",
            assignee=self.dev, reporter=self.manager,
        )
        response = self.manager_client.post(
            f"/api/v1/tasks/{task.id}/comments/",
            {"body": "Please look at this", "mentions": [self.dev.id]},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(
            Notification.objects.filter(user=self.dev, type="comment_mention").count(), 1
        )

    def test_list_is_mine_only_and_read_works(self):
        Notification.objects.create(user=self.dev, type="task_assigned", title="One")
        Notification.objects.create(user=self.manager, type="task_assigned", title="Two")
        listed = self.dev_client.get("/api/v1/notifications/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([n["title"] for n in listed.data["results"]], ["One"])
        note_id = listed.data["results"][0]["id"]
        read = self.dev_client.post(f"/api/v1/notifications/{note_id}/read/", {}, format="json")
        self.assertEqual(read.status_code, 200)
        self.assertTrue(read.data["is_read"])
        # A second notification, then read-all clears it.
        Notification.objects.create(user=self.dev, type="overdue", title="Three")
        all_read = self.dev_client.post("/api/v1/notifications/read-all/", {}, format="json")
        self.assertEqual(all_read.data["marked_read"], 1)
        self.assertEqual(Notification.objects.filter(user=self.dev, is_read=False).count(), 0)

    def test_deadline_command_notifies_once_per_day(self):
        from datetime import date, timedelta

        Task.objects.create(
            project=self.project, title="Due tomorrow", status="todo",
            assignee=self.dev, reporter=self.manager,
            due_date=date.today() + timedelta(days=1),
        )
        call_command("check_deadlines")
        self.assertEqual(
            Notification.objects.filter(user=self.dev, type="deadline_reminder").count(), 1
        )
        # Running the command again the same day creates no duplicate.
        call_command("check_deadlines")
        self.assertEqual(
            Notification.objects.filter(user=self.dev, type="deadline_reminder").count(), 1
        )
