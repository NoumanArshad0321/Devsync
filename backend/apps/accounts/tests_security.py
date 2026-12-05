"""
Phase 6 security tests.

These prove the Phase 5 endpoints enforce the same rules as the
rest of the API: a developer cannot plan a sprint, connect GitHub or
generate a report, and NOBODY can read another project's data —
including through the analytics, risk, workload and GitHub activity
endpoints — by calling the API directly. Frontend hiding is
presentation only; these tests call the API, not the UI.
"""
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    make_org_team,
)
from apps.notifications.models import Notification
from apps.tasks.models import Task


class Phase5CrossProjectTests(TestCase):
    """A developer who is a member of project A gets 404 (not data)
    on project B, and 403 on manager-only actions in project A."""

    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager, name="Mine")
        add_project_member(self.project, self.dev, "developer")
        # A second project the developer is NOT a member of.
        self.other = create_project(self.org, self.manager, name="Not mine")
        Task.objects.create(
            project=self.other, title="Secret task", status="todo",
            reporter=self.manager,
        )
        self.dev_client = auth_client(self.dev)
        self.manager_client = auth_client(self.manager)

    def test_developer_cannot_plan_ai_in_own_project(self):
        response = self.dev_client.post(
            f"/api/v1/projects/{self.project.id}/sprints/plan-ai/",
            {"duration_days": 14, "goals": "ship it"},
        )
        self.assertEqual(response.status_code, 403)

    def test_developer_cannot_plan_ai_in_other_project(self):
        response = self.dev_client.post(
            f"/api/v1/projects/{self.other.id}/sprints/plan-ai/",
            {"duration_days": 14, "goals": "ship it"},
        )
        # 404, not 403: the API must not confirm the project exists.
        self.assertEqual(response.status_code, 404)

    def test_developer_cannot_read_other_project_analytics(self):
        response = self.dev_client.get(
            f"/api/v1/projects/{self.other.id}/analytics/contributions/"
        )
        self.assertEqual(response.status_code, 404)

    def test_developer_cannot_analyze_risk_on_other_project(self):
        response = self.dev_client.post(
            f"/api/v1/projects/{self.other.id}/risk/analyze/"
        )
        self.assertEqual(response.status_code, 404)

    def test_developer_cannot_recommend_workload_on_other_project(self):
        response = self.dev_client.post(
            f"/api/v1/projects/{self.other.id}/workload/recommend/",
            {"task_title": "New thing", "estimated_hours": 4},
        )
        self.assertEqual(response.status_code, 404)

    def test_developer_cannot_read_other_project_github_activity(self):
        response = self.dev_client.get(
            f"/api/v1/projects/{self.other.id}/github/activity/"
        )
        self.assertEqual(response.status_code, 404)

    def test_developer_cannot_generate_report_for_other_project(self):
        response = self.dev_client.post(
            f"/api/v1/projects/{self.other.id}/reports/"
        )
        self.assertEqual(response.status_code, 404)

    def test_developer_cannot_download_other_projects_report(self):
        # Manager generates a report on the other project; the
        # developer must not be able to download it by id.
        report = self.manager_client.post(
            f"/api/v1/projects/{self.other.id}/reports/"
        )
        self.assertEqual(report.status_code, 201)
        response = self.dev_client.get(f"/api/v1/reports/{report.data['id']}/")
        self.assertEqual(response.status_code, 404)

    def test_notifications_are_only_your_own(self):
        # A notification addressed to the manager is invisible to
        # the developer — both in the list and by direct id.
        note = Notification.objects.create(
            user=self.manager, type="task_assigned",
            title="For the manager", body="Not yours.",
        )
        listed = self.dev_client.get("/api/v1/notifications/")
        self.assertEqual(listed.status_code, 200)
        self.assertNotIn(
            note.id, [n["id"] for n in listed.data["results"]]
        )
        response = self.dev_client.get(f"/api/v1/notifications/{note.id}/")
        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_requests_get_401(self):
        anon = APIClient()
        for url in (
            f"/api/v1/projects/{self.project.id}/sprints/plan-ai/",
            f"/api/v1/projects/{self.project.id}/github/activity/",
            f"/api/v1/projects/{self.project.id}/analytics/contributions/",
            f"/api/v1/projects/{self.project.id}/reports/",
            "/api/v1/notifications/",
        ):
            response = anon.get(url)
            self.assertEqual(response.status_code, 401, url)


class LoginThrottleTests(TestCase):
    """Phase 6 — login attempts are rate-limited, so password
    guessing cannot run unchecked.

    Implementation note (worth knowing for the viva): DRF binds
    throttle rates to the throttle *classes* at import time
    (``THROTTLE_RATES`` is a class attribute), so ``override_settings``
    alone cannot lower the rate inside a test — the test patches the
    class attribute instead, and the cache is cleared before and
    after so other tests are unaffected."""

    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_repeated_failed_logins_are_throttled(self):
        from unittest import mock

        from rest_framework.throttling import SimpleRateThrottle

        rates = {
            "anon": "1000/hour", "user": "1000/hour",
            "login": "3/min", "register": "3/min",
        }
        with mock.patch.object(SimpleRateThrottle, "THROTTLE_RATES", rates):
            client = APIClient()
            for _ in range(3):
                response = client.post(
                    "/api/v1/auth/login/",
                    {"username": "throttle-user", "password": "WrongPass123!"},
                )
                self.assertEqual(response.status_code, 401)
            response = client.post(
                "/api/v1/auth/login/",
                {"username": "throttle-user", "password": "WrongPass123!"},
            )
            self.assertEqual(response.status_code, 429)
