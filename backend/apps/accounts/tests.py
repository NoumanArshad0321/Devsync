"""Auth + organisation tests (Phase 2 scope)."""
import time

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.common.test_helpers import PASSWORD, add_org_member, auth_client, create_org, create_user, make_org_team


class AuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = create_user("alice")

    def test_register_creates_user_profile_and_returns_tokens(self):
        response = self.client.post("/api/v1/auth/register/", {
            "username": "bob", "email": "bob@example.com", "password": "StrongPass123!",
            "first_name": "Bob",
        })
        self.assertEqual(response.status_code, 201)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["username"], "bob")
        # A profile is created automatically by the signal.
        from apps.accounts.models import UserProfile

        self.assertTrue(UserProfile.objects.filter(user__username="bob").exists())

    def test_register_duplicate_email_fails(self):
        response = self.client.post("/api/v1/auth/register/", {
            "username": "alice2", "email": "alice@example.com", "password": "StrongPass123!",
        })
        self.assertEqual(response.status_code, 400)

    def test_register_short_password_fails(self):
        response = self.client.post("/api/v1/auth/register/", {
            "username": "shorty", "email": "shorty@example.com", "password": "123",
        })
        self.assertEqual(response.status_code, 400)

    def test_login_success_returns_tokens_and_user(self):
        response = self.client.post("/api/v1/auth/login/", {
            "username": "alice", "password": PASSWORD,
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["username"], "alice")

    def test_login_wrong_password_is_401(self):
        response = self.client.post("/api/v1/auth/login/", {
            "username": "alice", "password": "WrongPass123!",
        })
        self.assertEqual(response.status_code, 401)

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)

    def test_me_returns_user_and_profile(self):
        client = auth_client(self.user)
        response = client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user"]["username"], "alice")
        self.assertEqual(response.data["profile"]["capacity_hours_per_week"], 40)

    def test_refresh_returns_new_access_token(self):
        login = self.client.post("/api/v1/auth/login/", {"username": "alice", "password": PASSWORD})
        response = self.client.post("/api/v1/auth/refresh/", {"refresh": login.data["refresh"]})
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)

    def test_expired_access_token_is_rejected(self):
        token = AccessToken.for_user(self.user)
        token["exp"] = int(time.time()) - 10  # expired 10 seconds ago
        response = self.client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(response.status_code, 401)

    def test_logout_blacklists_refresh_token(self):
        login = self.client.post("/api/v1/auth/login/", {"username": "alice", "password": PASSWORD})
        refresh = login.data["refresh"]
        response = self.client.post("/api/v1/auth/logout/", {"refresh": refresh})
        self.assertEqual(response.status_code, 204)
        # The same refresh token can no longer be used.
        response = self.client.post("/api/v1/auth/refresh/", {"refresh": refresh})
        self.assertEqual(response.status_code, 401)


class OrganizationTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.developer = make_org_team()
        self.outsider = create_user("outsider")

    def test_create_org_makes_creator_admin(self):
        client = auth_client(self.outsider)
        response = client.post("/api/v1/organizations/", {"name": "New Org"})
        self.assertEqual(response.status_code, 201)
        members = client.get(f"/api/v1/organizations/{response.data['id']}/members/")
        self.assertEqual(members.data[0]["role"], "admin")

    def test_org_list_only_shows_member_orgs(self):
        client = auth_client(self.outsider)
        response = client.get("/api/v1/organizations/")
        self.assertEqual(response.data["results"], [])
        client = auth_client(self.developer)
        response = client.get("/api/v1/organizations/")
        self.assertEqual(len(response.data["results"]), 1)

    def test_non_member_org_is_404_not_403(self):
        client = auth_client(self.outsider)
        response = client.get(f"/api/v1/organizations/{self.org.id}/")
        self.assertEqual(response.status_code, 404)

    def test_invite_by_manager_ok(self):
        newcomer = create_user("newcomer")
        client = auth_client(self.manager)
        response = client.post(f"/api/v1/organizations/{self.org.id}/invite/", {
            "username": "newcomer", "role": "developer",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["username"], "newcomer")

    def test_invite_by_developer_is_403(self):
        newcomer = create_user("newcomer2")
        client = auth_client(self.developer)
        response = client.post(f"/api/v1/organizations/{self.org.id}/invite/", {
            "username": "newcomer2", "role": "developer",
        })
        self.assertEqual(response.status_code, 403)

    def test_invite_unknown_user_is_404(self):
        client = auth_client(self.admin)
        response = client.post(f"/api/v1/organizations/{self.org.id}/invite/", {
            "username": "ghost", "role": "developer",
        })
        self.assertEqual(response.status_code, 404)

    def test_org_update_by_non_admin_is_403(self):
        client = auth_client(self.manager)
        response = client.patch(f"/api/v1/organizations/{self.org.id}/", {"name": "Renamed"})
        self.assertEqual(response.status_code, 403)
