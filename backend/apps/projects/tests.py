"""Project, member and milestone tests (Phase 2 scope)."""
from django.test import TestCase

from apps.common.test_helpers import (
    add_org_member,
    add_project_member,
    auth_client,
    create_project,
    create_user,
    make_org_team,
)
from apps.tasks.models import Task


class ProjectTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.developer = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.developer, "developer")
        self.outsider = create_user("outsider")
        add_org_member(self.org, self.outsider, "developer")

    def test_manager_creates_project(self):
        client = auth_client(self.manager)
        response = client.post("/api/v1/projects/", {
            "organization": self.org.id, "name": "Mobile App", "status": "planning",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["progress_percent"], 0)

    def test_developer_cannot_create_project(self):
        client = auth_client(self.developer)
        response = client.post("/api/v1/projects/", {
            "organization": self.org.id, "name": "Sneaky Project",
        })
        self.assertEqual(response.status_code, 403)

    def test_non_member_project_is_404(self):
        stranger = create_user("stranger")
        client = auth_client(stranger)
        response = client.get(f"/api/v1/projects/{self.project.id}/")
        self.assertEqual(response.status_code, 404)

    def test_member_can_view_project(self):
        client = auth_client(self.developer)
        response = client.get(f"/api/v1/projects/{self.project.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "Website Redesign")

    def test_org_admin_can_view_project_without_membership(self):
        client = auth_client(self.admin)
        response = client.get(f"/api/v1/projects/{self.project.id}/")
        self.assertEqual(response.status_code, 200)

    def test_progress_endpoint_counts_tasks(self):
        Task.objects.create(project=self.project, title="Done", status="completed", reporter=self.manager)
        Task.objects.create(project=self.project, title="Open", status="todo", reporter=self.manager)
        Task.objects.create(project=self.project, title="Blocked", status="blocked", reporter=self.manager)
        client = auth_client(self.manager)
        response = client.get(f"/api/v1/projects/{self.project.id}/progress/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_tasks"], 3)
        self.assertEqual(response.data["completed_tasks"], 1)
        self.assertEqual(response.data["blocked_tasks"], 1)
        self.assertEqual(response.data["progress_percent"], 33)

    def test_developer_cannot_edit_project(self):
        client = auth_client(self.developer)
        response = client.patch(f"/api/v1/projects/{self.project.id}/", {"name": "Hijacked"})
        self.assertEqual(response.status_code, 403)

    def test_add_member_by_manager_ok(self):
        client = auth_client(self.manager)
        response = client.post(f"/api/v1/projects/{self.project.id}/members/", {
            "user": self.outsider.id, "role": "developer",
        })
        self.assertEqual(response.status_code, 201)

    def test_add_member_by_developer_is_403(self):
        client = auth_client(self.developer)
        response = client.post(f"/api/v1/projects/{self.project.id}/members/", {
            "user": self.outsider.id, "role": "developer",
        })
        self.assertEqual(response.status_code, 403)

    def test_milestone_create_by_manager_ok(self):
        client = auth_client(self.manager)
        response = client.post(f"/api/v1/projects/{self.project.id}/milestones/", {
            "title": "Beta launch", "status": "pending",
        })
        self.assertEqual(response.status_code, 201)

    def test_milestone_create_by_developer_is_403(self):
        client = auth_client(self.developer)
        response = client.post(f"/api/v1/projects/{self.project.id}/milestones/", {
            "title": "Beta launch",
        })
        self.assertEqual(response.status_code, 403)
