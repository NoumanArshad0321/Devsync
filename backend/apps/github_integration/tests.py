"""
GitHub integration tests (Phase 5).

The GitHub API is mocked everywhere — no test ever touches the
real github.com. What is tested is OUR side: token encryption,
connect validation, webhook signature verification, idempotency,
and that the token never appears in any API response.
"""
import hashlib
import hmac
import json
from unittest.mock import patch

from django.test import TestCase

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    make_org_team,
)
from apps.tasks.models import Task

from .crypto import decrypt_token, encrypt_token
from .models import GitHubEvent, GitHubRepository


def _repo(project, manager, secret="test-webhook-secret"):
    return GitHubRepository.objects.create(
        project=project, repo_full_name="acme/demo", repo_url="https://github.com/acme/demo",
        default_branch="main", token_encrypted=encrypt_token("ghp_testtoken"),
        webhook_secret=secret, connected_by=manager,
    )


class CryptoTests(TestCase):
    def test_token_roundtrip(self):
        self.assertEqual(decrypt_token(encrypt_token("ghp_abc123")), "ghp_abc123")
        self.assertEqual(encrypt_token(""), "")
        self.assertEqual(decrypt_token(""), "")
        # The stored value is not the plaintext token.
        self.assertNotIn("ghp_abc123", encrypt_token("ghp_abc123"))


class ConnectTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        self.client = auth_client(self.manager)

    def test_connect_validates_repo_and_never_returns_token(self):
        with patch("apps.github_integration.views.get_repo") as mock_get:
            mock_get.return_value = {
                "full_name": "acme/demo", "html_url": "https://github.com/acme/demo",
                "default_branch": "main",
            }
            response = self.client.post(
                f"/api/v1/projects/{self.project.id}/github/connect/",
                {"repo_full_name": "acme/demo", "token": "ghp_secret-token"},
                format="json",
            )
        self.assertEqual(response.status_code, 201, response.data)
        body = json.dumps(response.data)
        self.assertNotIn("ghp_secret-token", body)
        self.assertNotIn("token_encrypted", body)
        self.assertIn("webhook_secret", response.data)  # shown once, at connect
        repo = GitHubRepository.objects.get(project=self.project)
        self.assertEqual(decrypt_token(repo.token_encrypted), "ghp_secret-token")

    def test_connect_rejects_unknown_repo(self):
        with patch("apps.github_integration.views.get_repo") as mock_get:
            from apps.github_integration.github_api import GitHubError

            mock_get.side_effect = GitHubError("Repository 'nope/nope' was not found on GitHub.")
            response = self.client.post(
                f"/api/v1/projects/{self.project.id}/github/connect/",
                {"repo_full_name": "nope/nope"}, format="json",
            )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(GitHubRepository.objects.filter(project=self.project).exists())

    def test_developer_cannot_connect(self):
        response = auth_client(self.dev).post(
            f"/api/v1/projects/{self.project.id}/github/connect/",
            {"repo_full_name": "acme/demo"}, format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_sync_stores_new_events(self):
        repo = _repo(self.project, self.manager)
        events = [{
            "id": "evt-1", "type": "PullRequestEvent",
            "actor": {"login": "sara"},
            "created_at": "2026-12-05T10:00:00Z",
            "payload": {
                "action": "opened",
                "pull_request": {"title": "Add login", "html_url": "https://github.com/acme/demo/pull/1"},
            },
        }, {
            "id": "evt-2", "type": "IssuesEvent",
            "actor": {"login": "omar"},
            "created_at": "2026-12-05T11:00:00Z",
            "payload": {
                "action": "closed",
                "issue": {"title": "Crash on start", "html_url": "https://github.com/acme/demo/issues/2"},
            },
        }]
        with patch("apps.github_integration.views.list_events", return_value=events):
            response = self.client.post(
                f"/api/v1/projects/{self.project.id}/github/repos/{repo.id}/sync/",
                {}, format="json",
            )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(GitHubEvent.objects.filter(repository=repo).count(), 2)
        activity = self.client.get(f"/api/v1/projects/{self.project.id}/github/activity/")
        self.assertEqual(activity.status_code, 200)
        self.assertTrue(activity.data["connected"])
        self.assertEqual(len(activity.data["results"]), 2)

    def test_activity_says_not_connected_when_empty(self):
        activity = self.client.get(f"/api/v1/projects/{self.project.id}/github/activity/")
        self.assertEqual(activity.status_code, 200)
        self.assertFalse(activity.data["connected"])
        self.assertEqual(activity.data["results"], [])


class WebhookTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        self.repo = _repo(self.project, self.manager)
        self.task = Task.objects.create(
            project=self.project, title="Add login", status="todo",
            assignee=self.dev, reporter=self.manager,
        )

    def _post(self, payload, secret="test-webhook-secret", event="pull_request", delivery="d-1"):
        body = json.dumps(payload).encode()
        signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        from django.test import Client

        return Client().post(
            "/api/v1/webhooks/github/", data=body, content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=signature,
            HTTP_X_GITHUB_EVENT=event,
            HTTP_X_GITHUB_DELIVERY=delivery,
        )

    def test_valid_pr_webhook_creates_event_and_links_task(self):
        payload = {
            "repository": {"full_name": "acme/demo"},
            "action": "opened",
            "pull_request": {
                "title": "Add login", "html_url": "https://github.com/acme/demo/pull/1",
                "user": {"login": "sara"}, "created_at": "2026-12-05T10:00:00Z",
                "body": f"Implements #{self.task.id}",
            },
        }
        response = self._post(payload)
        self.assertEqual(response.status_code, 200, response.content)
        event = GitHubEvent.objects.get(repository=self.repo)
        self.assertEqual(event.event_type, "pr_opened")
        self.assertEqual(event.linked_task_id, self.task.id)

    def test_bad_signature_is_rejected(self):
        payload = {
            "repository": {"full_name": "acme/demo"}, "action": "opened",
            "pull_request": {"title": "x", "html_url": "https://example.com", "user": {"login": "s"}, "created_at": "2026-12-05T10:00:00Z"},
        }
        response = self._post(payload, secret="wrong-secret")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(GitHubEvent.objects.count(), 0)

    def test_duplicate_delivery_is_ignored(self):
        payload = {
            "repository": {"full_name": "acme/demo"}, "action": "opened",
            "pull_request": {"title": "Add login", "html_url": "https://github.com/acme/demo/pull/1", "user": {"login": "sara"}, "created_at": "2026-12-05T10:00:00Z", "body": ""},
        }
        self.assertEqual(self._post(payload).status_code, 200)
        self.assertEqual(self._post(payload).status_code, 200)
        self.assertEqual(GitHubEvent.objects.count(), 1)

    def test_unknown_repo_is_404(self):
        payload = {"repository": {"full_name": "someone/else"}, "action": "opened",
                   "pull_request": {"title": "x", "html_url": "https://example.com", "user": {"login": "s"}, "created_at": "2026-12-05T10:00:00Z"}}
        self.assertEqual(self._post(payload).status_code, 404)


class TaskLinkTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        self.task = Task.objects.create(
            project=self.project, title="Add login", status="todo",
            assignee=self.dev, reporter=self.manager,
        )
        self.client = auth_client(self.manager)

    def test_link_by_url_validates_against_github(self):
        with patch("apps.github_integration.views.get_issue_or_pr") as mock_get:
            mock_get.return_value = {
                "kind": "pr", "number": 7, "title": "Add login",
                "state": "open", "url": "https://github.com/acme/demo/pull/7",
            }
            response = self.client.post(
                f"/api/v1/tasks/{self.task.id}/github-links/",
                {"url": "https://github.com/acme/demo/pull/7"}, format="json",
            )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["title"], "Add login")
        self.assertEqual(response.data["kind"], "pr")
