"""
Notifications (Phase 5) — in-app first, email best-effort.

One row per thing a user should be told about. The in-app list is
the reliable channel: it is created in the same request as the event
that triggered it, so it can never be lost. Email is a bonus — it is
attempted only when SMTP is configured (EMAIL_HOST set), any failure
is logged and swallowed, and it never fails the action that caused
the notification.
"""
from django.conf import settings
from django.db import models


class Notification(models.Model):
    TYPE_TASK_ASSIGNED = "task_assigned"
    TYPE_DEADLINE_REMINDER = "deadline_reminder"
    TYPE_OVERDUE = "overdue"
    TYPE_PROJECT_INVITATION = "project_invitation"
    TYPE_COMMENT_MENTION = "comment_mention"
    TYPE_SPRINT_STARTED = "sprint_started"
    TYPE_SPRINT_COMPLETED = "sprint_completed"
    TYPE_HIGH_RISK = "high_risk"
    TYPE_CHOICES = [
        (TYPE_TASK_ASSIGNED, "Task assigned"),
        (TYPE_DEADLINE_REMINDER, "Deadline approaching"),
        (TYPE_OVERDUE, "Task overdue"),
        (TYPE_PROJECT_INVITATION, "Project invitation"),
        (TYPE_COMMENT_MENTION, "Mentioned in a comment"),
        (TYPE_SPRINT_STARTED, "Sprint started"),
        (TYPE_SPRINT_COMPLETED, "Sprint completed"),
        (TYPE_HIGH_RISK, "High-risk project alert"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    # Where the frontend should take the user, e.g. "/projects/3/tasks/12".
    link = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read", "-created_at"])]

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.user.username}: {self.title}"
