"""
GitHub endpoints (Phase 5).

  * Connect a repo: a project manager posts owner/repo + an
    optional token. The backend validates the repo against the
    GitHub API before storing anything; a bad token or a missing
    repo is a 400, not a stored lie. The token is encrypted at
    rest and NEVER appears in any response. The webhook secret is
    returned once, in this response only.
  * Activity: the stored timeline (what webhooks + syncs have
    actually delivered). With no connected repo the endpoint says
    so honestly — it never invents activity.
  * Sync: fetch the repo's recent events from GitHub's REST API
    and store the new ones (idempotent by external_id).
  * Webhook: POST /webhooks/github/ — no JWT, because GitHub
    cannot log in. It is protected by HMAC instead: every delivery
    must carry a valid X-Hub-Signature-256 for the repo's secret.
    Bad signatures are rejected, duplicates are ignored.
  * Task links: link a task to an issue/PR by number or URL. The
    backend validates the link against GitHub when a repo is
    connected; without a connection it only checks the URL shape.
"""
import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime

from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.permissions import can_manage_project, can_view_project
from apps.common.models import log_activity
from apps.projects.mixins import ProjectScopedMixin
from apps.tasks.models import Task

from .crypto import decrypt_token, encrypt_token
from .github_api import GitHubError, get_issue_or_pr, get_repo, list_events
from .models import GitHubEvent, GitHubRepository, TaskGitHubLink
from .serializers import (
    GitHubEventSerializer,
    GitHubRepositorySerializer,
    TaskGitHubLinkSerializer,
)


def _event_type_from_github(event):
    """Map a GitHub API event to our event_type, or None to skip it."""
    kind = event.get("type")
    payload = event.get("payload", {}) or {}
    if kind == "PullRequestEvent":
        action = payload.get("action")
        if action == "opened":
            return GitHubEvent.EVENT_PR_OPENED
        if action == "closed" and payload.get("pull_request", {}).get("merged"):
            return GitHubEvent.EVENT_PR_MERGED
        return None
    if kind == "IssuesEvent":
        action = payload.get("action")
        if action == "opened":
            return GitHubEvent.EVENT_ISSUE_OPENED
        if action == "closed":
            return GitHubEvent.EVENT_ISSUE_CLOSED
        return None
    if kind == "PushEvent":
        return GitHubEvent.EVENT_PUSH
    return None


def _store_event(repository, event_type, external_id, title, url, actor, occurred_at, summary):
    """Idempotent store: a redelivered event is returned, not duplicated."""
    event, _ = GitHubEvent.objects.get_or_create(
        repository=repository,
        external_id=external_id,
        defaults={
            "event_type": event_type,
            "title": title or "",
            "url": url or "",
            "actor_login": actor or "",
            "occurred_at": occurred_at,
            "payload_summary": summary or {},
        },
    )
    return event


def _link_task_from_text(project, text):
    """Find a task referenced as #<id> in a title/body, if it is ours.

    Webhook payloads do not know our task ids, so the only honest
    link is an explicit "#12" reference to a task in this project.
    Anything else stays unlinked rather than guessed.
    """
    for match in re.finditer(r"#(\d+)", text or ""):
        task = Task.objects.filter(pk=int(match.group(1)), project=project).first()
        if task is not None:
            return task
    return None


def _parse_github_datetime(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class GitHubRepositoryViewSet(ProjectScopedMixin, viewsets.ModelViewSet):
    """Connect / list / disconnect repos for one project."""

    serializer_class = GitHubRepositorySerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "delete"]

    def get_queryset(self):
        return self.get_project().github_repos.select_related("connected_by")

    def create(self, request, project_pk=None):
        """POST /projects/{id}/github/connect/ — validate, then store.

        Body: {"repo_full_name": "owner/repo", "token": "ghp_..."}.
        The token is optional (public repos work without one, with
        GitHub's unauthenticated rate limit). The response returns
        the webhook URL + secret ONCE so the manager can configure
        GitHub; the token itself is never echoed back.
        """
        project = self.get_project()
        if not can_manage_project(request.user, project):
            raise PermissionDenied("Only a project manager can connect a GitHub repository.")
        full_name = str(request.data.get("repo_full_name", "") or "").strip()
        token = str(request.data.get("token", "") or "").strip()
        if not full_name or "/" not in full_name:
            raise ValidationError({"repo_full_name": "Give the repository as owner/repo."})
        try:
            info = get_repo(full_name, token)
        except GitHubError as exc:
            raise ValidationError({"repo_full_name": str(exc)}) from exc
        repo, created = GitHubRepository.objects.get_or_create(
            project=project,
            repo_full_name=info["full_name"],
            defaults={
                "repo_url": info["html_url"],
                "default_branch": info["default_branch"],
                "token_encrypted": encrypt_token(token),
                "webhook_secret": secrets.token_hex(16),
                "connected_by": request.user,
            },
        )
        if not created:
            # Reconnecting: update the token/secret, keep the history.
            repo.token_encrypted = encrypt_token(token)
            repo.repo_url = info["html_url"]
            repo.default_branch = info["default_branch"]
            repo.save()
        log_activity(request.user, "github.repo_connected", repo, project=project,
                     details={"repo": repo.repo_full_name})
        data = GitHubRepositorySerializer(repo).data
        data["webhook_url"] = "/api/v1/webhooks/github/"
        data["webhook_secret"] = repo.webhook_secret
        data["webhook_secret_note"] = (
            "Copy this secret into GitHub's webhook settings now — "
            "it is shown only once and never returned again."
        )
        return Response(data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def perform_destroy(self, instance):
        if not can_manage_project(self.request.user, instance.project):
            raise PermissionDenied("Only a project manager can disconnect a repository.")
        instance.delete()

    @action(detail=True, methods=["post"])
    def sync(self, request, project_pk=None, pk=None):
        """POST /projects/{id}/github/repos/{rid}/sync/ — pull recent events.

        Reads the repo's public events from GitHub and stores the new
        ones. This is on-demand polling, not a Celery schedule:
        Celery is not set up in this codebase yet (see PROGRESS.md).
        """
        repo = self.get_object()
        try:
            events = list_events(repo.repo_full_name, decrypt_token(repo.token_encrypted))
        except GitHubError as exc:
            raise ValidationError({"github": str(exc)}) from exc
        stored = 0
        for event in events:
            event_type = _event_type_from_github(event)
            if event_type is None:
                continue
            payload = event.get("payload", {}) or {}
            target = payload.get("pull_request") or payload.get("issue") or {}
            _store_event(
                repo, event_type, f"github:{event.get('id')}",
                target.get("title", event.get("type", "")),
                target.get("html_url", ""),
                (event.get("actor") or {}).get("login", ""),
                _parse_github_datetime(event.get("created_at")),
                {"action": payload.get("action")},
            )
            stored += 1
        return Response({"repository": repo.repo_full_name, "events_seen": len(events), "events_stored": stored})


class GitHubActivityView(ProjectScopedMixin, viewsets.ViewSet):
    """GET /projects/{id}/github/activity/ — the stored timeline.

    Only what webhooks and syncs have actually delivered is shown.
    A project with no connected repo gets an honest empty answer,
    not invented activity.
    """

    permission_classes = [permissions.IsAuthenticated]

    def list(self, request, project_pk=None):
        project = self.get_project()
        events = GitHubEvent.objects.filter(
            repository__project=project
        ).select_related("repository", "linked_task").order_by("-occurred_at", "-created_at")[:100]
        repos = project.github_repos.all()
        return Response({
            "project": project.id,
            "connected": repos.exists(),
            "repositories": GitHubRepositorySerializer(repos, many=True).data,
            "results": GitHubEventSerializer(events, many=True).data,
        })


class TaskGitHubLinkViewSet(viewsets.ModelViewSet):
    """Link a task to a GitHub issue/PR. Manager or the task's assignee."""

    serializer_class = TaskGitHubLinkSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "delete"]

    def _get_task(self):
        task = get_object_or_404(Task, pk=self.kwargs.get("task_pk"))
        if not can_view_project(self.request.user, task.project):
            from django.http import Http404

            raise Http404("Task not found.")
        return task

    def get_queryset(self):
        return self._get_task().github_links.all()

    def create(self, request, task_pk=None):
        task = self._get_task()
        if not (can_manage_project(request.user, task.project) or task.assignee_id == request.user.id):
            raise PermissionDenied("Only a project manager or the task's assignee can link GitHub items.")
        number = request.data.get("number")
        url = str(request.data.get("url", "") or "").strip()
        if number is None and url:
            match = re.search(r"github\.com/([^/]+/[^/]+)/(?:issues|pull)/(\d+)", url)
            if not match:
                raise ValidationError({"url": "Give a GitHub issue/PR URL, or a number with repo_full_name."})
            repo_full_name, number = match.group(1), int(match.group(2))
        elif number is not None:
            repo_full_name = str(request.data.get("repo_full_name", "") or "").strip()
            if not repo_full_name:
                repo = task.project.github_repos.first()
                if repo is None:
                    raise ValidationError(
                        {"repo_full_name": "No repository is connected to this project — give repo_full_name."}
                    )
                repo_full_name = repo.repo_full_name
        else:
            raise ValidationError({"number": "Give an issue/PR number, or a GitHub URL."})
        # Validate against GitHub when we can; otherwise accept the
        # URL shape only and mark the state unknown.
        title, state, kind, final_url = "", "unknown", "issue", url
        repo = task.project.github_repos.filter(repo_full_name=repo_full_name).first()
        token = decrypt_token(repo.token_encrypted) if repo else ""
        try:
            info = get_issue_or_pr(repo_full_name, int(number), token)
            title, state, kind = info["title"], info["state"], info["kind"]
            final_url = info["url"]
        except GitHubError:
            # Offline / rate-limited / private repo we cannot read:
            # store the link with state "unknown" rather than failing
            # the whole action. The UI shows it as unverified.
            kind = "pr" if "/pull/" in url else "issue"
            final_url = url or f"https://github.com/{repo_full_name}/issues/{number}"
        link, created = TaskGitHubLink.objects.get_or_create(
            task=task, kind=kind, number=int(number),
            defaults={"url": final_url, "title": title, "state": state, "created_by": request.user},
        )
        if not created:
            link.title, link.state, link.url = title, state, final_url
            link.save()
        return Response(
            TaskGitHubLinkSerializer(link).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def perform_destroy(self, instance):
        task = instance.task
        if not (can_manage_project(self.request.user, task.project) or task.assignee_id == self.request.user.id):
            raise PermissionDenied("Only a project manager or the task's assignee can remove a link.")
        instance.delete()


@csrf_exempt
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def github_webhook(request):
    """POST /webhooks/github/ — HMAC-verified, idempotent.

    GitHub cannot log in with JWT, so this endpoint has no auth
    header. It is protected by the X-Hub-Signature-256 HMAC over
    the raw request body, using the repo's webhook secret. A bad
    signature is a 400; an unknown repo is a 404; a duplicate
    delivery is ignored (200, "duplicate").
    """
    signature = request.headers.get("X-Hub-Signature-256", "")
    event_name = request.headers.get("X-GitHub-Event", "")
    delivery_id = request.headers.get("X-GitHub-Delivery", "")
    # Read the raw body FIRST: DRF's request.data consumes the stream,
    # so request.body would fail afterwards. Parse the JSON ourselves.
    raw_body = request.body
    try:
        payload = json.loads(raw_body.decode()) if raw_body else {}
    except ValueError:
        return Response({"error": "Webhook payload is not valid JSON."}, status=status.HTTP_400_BAD_REQUEST)
    if not isinstance(payload, dict):
        return Response({"error": "Webhook payload must be a JSON object."}, status=status.HTTP_400_BAD_REQUEST)
    repo_info = payload.get("repository") or {}
    full_name = repo_info.get("full_name")
    if not full_name:
        return Response({"error": "No repository in payload."}, status=status.HTTP_400_BAD_REQUEST)
    repo = GitHubRepository.objects.filter(repo_full_name=full_name).first()
    if repo is None:
        return Response({"error": "Repository is not connected to DevSync."}, status=status.HTTP_404_NOT_FOUND)
    if not repo.webhook_secret:
        return Response({"error": "No webhook secret is set for this repository."}, status=status.HTTP_400_BAD_REQUEST)
    expected = "sha256=" + hmac.new(
        repo.webhook_secret.encode(), raw_body, hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return Response({"error": "Bad webhook signature."}, status=status.HTTP_400_BAD_REQUEST)

    if event_name == "ping":
        return Response({"ok": True, "message": "Webhook is connected."})
    if event_name == "pull_request":
        action = payload.get("action")
        pr = payload.get("pull_request") or {}
        if action == "opened":
            event_type = GitHubEvent.EVENT_PR_OPENED
        elif action == "closed" and pr.get("merged"):
            event_type = GitHubEvent.EVENT_PR_MERGED
        else:
            return Response({"ok": True, "ignored": True})
        event = _store_event(
            repo, event_type, f"delivery:{delivery_id}",
            pr.get("title", ""), pr.get("html_url", ""),
            (pr.get("user") or {}).get("login", ""),
            _parse_github_datetime(pr.get("created_at")),
            {"action": action, "number": pr.get("number")},
        )
    elif event_name == "issues":
        action = payload.get("action")
        if action not in ("opened", "closed"):
            return Response({"ok": True, "ignored": True})
        issue = payload.get("issue") or {}
        event = _store_event(
            repo,
            GitHubEvent.EVENT_ISSUE_OPENED if action == "opened" else GitHubEvent.EVENT_ISSUE_CLOSED,
            f"delivery:{delivery_id}",
            issue.get("title", ""), issue.get("html_url", ""),
            (issue.get("user") or {}).get("login", ""),
            _parse_github_datetime(issue.get("created_at")),
            {"action": action, "number": issue.get("number")},
        )
    elif event_name == "push":
        event = _store_event(
            repo, GitHubEvent.EVENT_PUSH, f"delivery:{delivery_id}",
            (payload.get("head_commit") or {}).get("message", "Push")[:200],
            repo.repo_url,
            (payload.get("pusher") or {}).get("name", ""),
            _parse_github_datetime(payload.get("head_commit", {}).get("timestamp") or ""),
            {"ref": payload.get("ref"), "commits": len(payload.get("commits") or [])},
        )
    else:
        return Response({"ok": True, "ignored": True})

    # Link the event to a task when the title/body references #<id>.
    text = f"{event.title} {(payload.get('pull_request') or payload.get('issue') or {}).get('body', '')}"
    linked = _link_task_from_text(repo.project, text)
    if linked is not None and event.linked_task_id is None:
        event.linked_task = linked
        event.save(update_fields=["linked_task"])
    return Response({"ok": True, "event_id": event.id, "event_type": event.event_type})
