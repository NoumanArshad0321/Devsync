"""
Requirements traceability (Phase 4).

A Requirement is one thing the software must do (functional) or one
quality it must have (non-functional). Each one gets a per-project
ID like REQ-001, and is linked to the Tasks that implement it.

Why this matters: a requirement with no linked task is work nobody
has planned — the traceability matrix makes those "orphans" visible
instead of letting them hide in a document.
"""
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Requirement(models.Model):
    TYPE_FUNCTIONAL = "functional"
    TYPE_NON_FUNCTIONAL = "non_functional"
    TYPE_CHOICES = [
        (TYPE_FUNCTIONAL, "Functional"),
        (TYPE_NON_FUNCTIONAL, "Non-functional"),
    ]

    PRIORITY_LOW = "low"
    PRIORITY_MEDIUM = "medium"
    PRIORITY_HIGH = "high"
    PRIORITY_CRITICAL = "critical"
    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "Low"),
        (PRIORITY_MEDIUM, "Medium"),
        (PRIORITY_HIGH, "High"),
        (PRIORITY_CRITICAL, "Critical"),
    ]

    STATUS_DRAFT = "draft"
    STATUS_APPROVED = "approved"
    STATUS_IMPLEMENTED = "implemented"
    STATUS_VERIFIED = "verified"
    STATUS_DEFERRED = "deferred"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_IMPLEMENTED, "Implemented"),
        (STATUS_VERIFIED, "Verified"),
        (STATUS_DEFERRED, "Deferred"),
    ]

    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="requirements"
    )
    # e.g. "REQ-001". Unique per project, assigned automatically.
    req_id = models.CharField(max_length=10, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_FUNCTIONAL)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    source = models.CharField(
        max_length=200, blank=True,
        help_text="Where this requirement came from (e.g. 'client meeting', 'SRS §3.2').",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="requirements_created",
    )
    # Bumped on every change, so a reviewer can tell whether the
    # requirement they approved is still the one they approved.
    version = models.PositiveIntegerField(default=1)
    # The tasks that implement this requirement.
    tasks = models.ManyToManyField(
        "tasks.Task", through="TaskRequirement", related_name="requirements", blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["req_id"]
        unique_together = ("project", "req_id")
        indexes = [models.Index(fields=["project", "status"])]

    def next_req_id(self):
        """Next free ID in this project: REQ-001, REQ-002, ..."""
        numbers = []
        for existing in Requirement.objects.filter(project=self.project).values_list("req_id", flat=True):
            match = re.fullmatch(r"REQ-(\d+)", existing or "")
            if match:
                numbers.append(int(match.group(1)))
        return f"REQ-{max(numbers, default=0) + 1:03d}"

    def save(self, *args, **kwargs):
        if not self.req_id:
            self.req_id = self.next_req_id()
        elif self.pk is not None:
            # An existing requirement is being changed: bump the version.
            # (Creation keeps version 1 — the `elif` skips new rows.)
            self.version = self.version + 1
        super().save(*args, **kwargs)

    @property
    def is_implemented(self):
        """Implemented or verified counts as done for the matrix."""
        return self.status in (self.STATUS_IMPLEMENTED, self.STATUS_VERIFIED)

    @property
    def is_orphan(self):
        """True when no task is linked — nobody has planned this work."""
        return not self.tasks.exists()

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.req_id} — {self.title}"


class TaskRequirement(models.Model):
    """The traceability link: this task implements this requirement."""

    requirement = models.ForeignKey(
        Requirement, on_delete=models.CASCADE, related_name="task_links"
    )
    task = models.ForeignKey(
        "tasks.Task", on_delete=models.CASCADE, related_name="requirement_links"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("requirement", "task")
        ordering = ["requirement__req_id", "task__title"]

    def clean(self):
        if self.requirement.project_id != self.task.project_id:
            raise ValidationError(
                "A requirement can only be linked to tasks in the same project."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.requirement.req_id} <- {self.task.title}"
