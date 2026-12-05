"""
Requirement + traceability tests (Phase 4 scope).
"""
from django.test import TestCase

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    create_user,
    make_org_team,
)
from apps.tasks.models import Task

from .models import Requirement, TaskRequirement


class RequirementTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.developer = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.developer, "developer")
        self.task = Task.objects.create(
            project=self.project, title="Build login page",
            status="completed", reporter=self.manager, assignee=self.developer,
        )

    def _create_req(self, client, title="Log in", **extra):
        data = {"title": title, "type": "functional", "priority": "high", "status": "approved"}
        data.update(extra)
        return client.post(f"/api/v1/projects/{self.project.id}/requirements/", data)

    def test_manager_creates_requirement_with_sequential_id(self):
        client = auth_client(self.manager)
        r1 = self._create_req(client, "Log in")
        r2 = self._create_req(client, "Log out")
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r1.data["req_id"], "REQ-001")
        self.assertEqual(r1.data["version"], 1)
        self.assertEqual(r2.data["req_id"], "REQ-002")

    def test_developer_cannot_create_requirement(self):
        client = auth_client(self.developer)
        response = self._create_req(client, "Sneaky requirement")
        self.assertEqual(response.status_code, 403)

    def test_non_member_requirement_list_is_404(self):
        stranger = create_user("stranger")
        client = auth_client(stranger)
        response = client.get(f"/api/v1/projects/{self.project.id}/requirements/")
        self.assertEqual(response.status_code, 404)

    def test_update_bumps_version(self):
        client = auth_client(self.manager)
        req_id = self._create_req(client, "Log in").data["id"]
        response = client.patch(
            f"/api/v1/projects/{self.project.id}/requirements/{req_id}/",
            {"title": "Log in securely"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version"], 2)
        self.assertEqual(response.data["title"], "Log in securely")

    def test_link_and_unlink_task(self):
        client = auth_client(self.manager)
        req_id = self._create_req(client, "Log in").data["id"]
        linked = client.post(
            f"/api/v1/projects/{self.project.id}/requirements/{req_id}/link-task/",
            {"task_id": self.task.id},
        )
        self.assertEqual(linked.status_code, 201)
        # Linking the same task twice is rejected.
        again = client.post(
            f"/api/v1/projects/{self.project.id}/requirements/{req_id}/link-task/",
            {"task_id": self.task.id},
        )
        self.assertEqual(again.status_code, 400)
        unlinked = client.post(
            f"/api/v1/projects/{self.project.id}/requirements/{req_id}/unlink-task/",
            {"task_id": self.task.id},
        )
        self.assertEqual(unlinked.status_code, 204)
        self.assertEqual(TaskRequirement.objects.count(), 0)

    def test_link_task_from_another_project_is_404(self):
        other = create_project(self.org, self.manager, name="Other Project")
        other_task = Task.objects.create(
            project=other, title="Other work", reporter=self.manager
        )
        client = auth_client(self.manager)
        req_id = self._create_req(client, "Log in").data["id"]
        response = client.post(
            f"/api/v1/projects/{self.project.id}/requirements/{req_id}/link-task/",
            {"task_id": other_task.id},
        )
        self.assertEqual(response.status_code, 404)

    def test_traceability_counts_and_orphans(self):
        client = auth_client(self.manager)
        # 4 requirements: 1 implemented + linked, 1 approved + linked,
        # 1 draft + linked, 1 draft with NO task (the orphan).
        implemented = self._create_req(
            client, "Log in", status="implemented").data["id"]
        approved = self._create_req(client, "Log out").data["id"]
        draft = self._create_req(client, "Reset password", status="draft").data["id"]
        orphan = self._create_req(client, "Pay securely", status="draft").data["id"]
        for req_id in (implemented, approved, draft):
            client.post(
                f"/api/v1/projects/{self.project.id}/requirements/{req_id}/link-task/",
                {"task_id": self.task.id},
            )
        response = client.get(f"/api/v1/projects/{self.project.id}/traceability/")
        self.assertEqual(response.status_code, 200)
        summary = response.data["summary"]
        self.assertEqual(summary["total_requirements"], 4)
        self.assertEqual(summary["implemented_requirements"], 1)
        self.assertEqual(summary["pending_requirements"], 3)
        self.assertEqual(summary["requirements_without_tasks"], 1)
        self.assertEqual(summary["completion_percent"], 25)
        # The orphan is named explicitly, not hidden in the matrix.
        orphan_row = next(
            row for row in response.data["matrix"] if row["id"] == orphan
        )
        self.assertTrue(orphan_row["is_orphan"])
        self.assertEqual(orphan_row["linked_tasks"], [])
        self.assertEqual(summary["orphan_req_ids"], [orphan_row["req_id"]])

    def test_traceability_empty_project(self):
        empty = create_project(self.org, self.manager, name="Empty Project")
        client = auth_client(self.manager)
        response = client.get(f"/api/v1/projects/{empty.id}/traceability/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["total_requirements"], 0)
        self.assertEqual(response.data["summary"]["completion_percent"], 0)
        self.assertEqual(response.data["matrix"], [])
