"""Activity log endpoint tests (Phase 2 scope)."""
from django.test import TestCase

from apps.common.models import ActivityLog
from apps.common.test_helpers import add_project_member, auth_client, create_project, create_user, make_org_team


class ActivityLogTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.developer = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.developer, "developer")
        ActivityLog.objects.create(
            actor=self.manager, action="project.created",
            object_type="project", object_id=self.project.id, project=self.project,
        )

    def test_member_can_list_activity(self):
        client = auth_client(self.developer)
        response = client.get("/api/v1/activity/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)

    def test_non_member_sees_no_activity(self):
        stranger = create_user("stranger")
        client = auth_client(stranger)
        response = client.get("/api/v1/activity/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

    def test_activity_is_read_only(self):
        client = auth_client(self.manager)
        response = client.post("/api/v1/activity/", {
            "action": "fake", "object_type": "task", "object_id": 1,
        })
        self.assertEqual(response.status_code, 405)


class HealthCheckTests(TestCase):
    """Phase 6 — GET /api/v1/health/ answers 200 without auth, so
    Render can check the service is up. It must not need a login
    and must not leak anything."""

    def test_health_is_public(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"status": "ok"})
