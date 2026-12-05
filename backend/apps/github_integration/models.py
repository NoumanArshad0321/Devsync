"""
GitHub models (Phase 5).

  * GitHubRepository — one connected repo for one project. The
    access token is stored ENCRYPTED (see crypto.py); the field
    holding it is never included in any serializer, so no API
    response can ever leak it. `webhook_secret` is the shared secret
    GitHub signs webhook deliveries with; it is returned ONCE, in
    the connect response, so the manager can paste it into GitHub's
    webhook settings — never again after that.
  * GitHubEvent — one timeline entry (PR opened/merged, issue
    opened/closed, push). `external_id` is unique per repository,
    which is what makes webhook handling idempotent: a redelivered
    event is ignored, not stored twice.
  * TaskGitHubLink — a task linked to one GitHub issue or PR.
"""
from django.conf import settings
from django.db import models


class GitHubRepository(models.Model):
    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="github_repos"
    )
    repo_full_name = models.CharField(max_length=200, help_text="owner/repo")
    repo_url = models.URLField()
    default_branch = models.CharField(max_length=100, default="main")
    # Encrypted with Fernet (crypto.py). Never serialised, never logged.
    token_encrypted = models.TextField(blank=True)
    # Shared webhook secret, returned once at connect time only.
    webhook_secret = models.CharField(max_length=64, blank=True)
    connected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="github_repos_connected",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("project", "repo_full_name")
        ordering = ["-created_at"]

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.repo_full_name} ({self.project.name})"


class GitHubEvent(models.Model):
    EVENT_PR_OPENED = "pr_opened"
    EVENT_PR_MERGED = "pr_merged"
    EVENT_ISSUE_OPENED = "issue_opened"
    EVENT_ISSUE_CLOSED = "issue_closed"
    EVENT_PUSH = "push"
    EVENT_CHOICES = [
        (EVENT_PR_OPENED, "Pull request opened"),
        (EVENT_PR_MERGED, "Pull request merged"),
        (EVENT_ISSUE_OPENED, "Issue opened"),
        (EVENT_ISSUE_CLOSED, "Issue closed"),
        (EVENT_PUSH, "Push"),
    ]

    repository = models.ForeignKey(
        GitHubRepository, on_delete=models.CASCADE, related_name="events"
    )
    event_type = models.CharField(max_length=20, choices=EVENT_CHOICES)
    # Unique per repository: GitHub's delivery/event id. Redeliveries
    # are ignored because of this constraint.
    external_id = models.CharField(max_length=200)
    title = models.CharField(max_length=300, blank=True)
    url = models.URLField(blank=True)
    actor_login = models.CharField(max_length=100, blank=True)
    linked_task = models.ForeignKey(
        "tasks.Task", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="github_events",
    )
    occurred_at = models.DateTimeField(null=True, blank=True)
    payload_summary = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("repository", "external_id")
        ordering = ["-occurred_at", "-created_at"]
        indexes = [models.Index(fields=["repository", "-occurred_at"])]

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.event_type}: {self.title}"


class TaskGitHubLink(models.Model):
    """A task linked to one GitHub issue or PR, validated by the backend."""

    KIND_ISSUE = "issue"
    KIND_PR = "pr"
    KIND_CHOICES = [(KIND_ISSUE, "Issue"), (KIND_PR, "Pull request")]

    task = models.ForeignKey(
        "tasks.Task", on_delete=models.CASCADE, related_name="github_links"
    )
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    number = models.PositiveIntegerField()
    url = models.URLField()
    title = models.CharField(max_length=300, blank=True)
    state = models.CharField(max_length=20, default="open")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="github_links_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("task", "kind", "number")
        ordering = ["-created_at"]

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.task.title} -> {self.kind} #{self.number}"
