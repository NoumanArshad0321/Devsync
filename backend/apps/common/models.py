"""
Cross-cutting models.

ActivityLog is append-only: one row per meaningful write, recording
who did what to which object. It feeds the activity timeline, the
audit view and (in later phases) contribution analytics.
"""
from django.conf import settings
from django.db import models


class ActivityLog(models.Model):
    """A single audited action. Never edited or deleted by the API."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
        help_text="Who did it. Null only for system actions.",
    )
    action = models.CharField(
        max_length=100,
        help_text="e.g. 'project.created', 'task.status_changed'.",
    )
    object_type = models.CharField(max_length=50, help_text="e.g. 'project', 'task'.")
    object_id = models.PositiveIntegerField()
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "-created_at"]),
            models.Index(fields=["object_type", "object_id"]),
        ]

    def __str__(self):  # pragma: no cover - admin display
        actor = self.actor.username if self.actor else "system"
        return f"{actor} {self.action} {self.object_type}#{self.object_id}"


def log_activity(actor, action, obj, project=None, details=None):
    """Create an ActivityLog row. Safe to call from any view/service.

    `obj` is any model instance; its class name (lowercased) and pk
    become object_type / object_id.
    """
    return ActivityLog.objects.create(
        actor=actor,
        action=action,
        object_type=obj.__class__.__name__.lower(),
        object_id=obj.pk,
        project=project,
        details=details or {},
    )
