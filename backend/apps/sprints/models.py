"""
Sprints (Phase 5).

  * Sprint — a time-boxed chunk of work for one project. Only ONE
    sprint may be "active" per project at a time; that rule is
    enforced in `clean()` and in the view, not just in the UI.
  * SprintTask — which tasks belong to a sprint (unique pair). This
    is the canonical membership: Task has no sprint foreign key, so
    a task can only be in one sprint through this table's unique
    constraint per (sprint, task) — and a task in an active sprint
    is checked in the planner, not here.
  * SprintPlan — a DRAFT sprint plan from the AI sprint planner
    (Gemini) or the rule-based fallback. A draft creates NOTHING
    until a manager approves it; approval is what creates the real
    Sprint and assigns the tasks. The `source` field is the honest
    label ("ai" vs "rule") shown in the UI.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Sprint(models.Model):
    STATUS_PLANNED = "planned"
    STATUS_ACTIVE = "active"
    STATUS_COMPLETED = "completed"
    STATUS_CHOICES = [
        (STATUS_PLANNED, "Planned"),
        (STATUS_ACTIVE, "Active"),
        (STATUS_COMPLETED, "Completed"),
    ]

    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="sprints"
    )
    name = models.CharField(max_length=200)
    goal = models.TextField(blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PLANNED)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sprints_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["project", "status"])]

    def clean(self):
        # One active sprint per project: a second active sprint is a
        # data error, not a UI problem, so the model refuses it.
        if self.status == self.STATUS_ACTIVE:
            clash = Sprint.objects.filter(
                project=self.project, status=self.STATUS_ACTIVE
            ).exclude(pk=self.pk).exists()
            if clash:
                raise ValidationError(
                    "This project already has an active sprint. "
                    "Complete or pause it before starting another."
                )
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError("A sprint cannot end before it starts.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def task_counts(self):
        """(total, completed) in ONE aggregate query.

        Phase 6 — the old task_count / completed_task_count /
        progress_percent properties each ran their own COUNT, so
        reading a sprint's progress cost 3-5 queries. Callers that
        need all three numbers should use this once.
        """
        from django.db.models import Count, Q

        counts = self.sprint_tasks.aggregate(
            total=Count("id"),
            completed=Count("id", filter=Q(task__status="completed")),
        )
        return counts["total"], counts["completed"]

    @property
    def task_count(self):
        return self.task_counts()[0]

    @property
    def completed_task_count(self):
        return self.task_counts()[1]

    @property
    def progress_percent(self):
        total, completed = self.task_counts()
        if total == 0:
            return 0
        return round(completed / total * 100)

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.name} ({self.project.name})"


class SprintTask(models.Model):
    """One task in one sprint. Unique pair: a task joins a sprint once."""

    sprint = models.ForeignKey(Sprint, on_delete=models.CASCADE, related_name="sprint_tasks")
    task = models.ForeignKey(
        "tasks.Task", on_delete=models.CASCADE, related_name="sprint_memberships"
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("sprint", "task")
        ordering = ["added_at"]

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.task.title} in {self.sprint.name}"


class SprintPlan(models.Model):
    """A draft sprint plan. Drafts create nothing until approved."""

    SOURCE_AI = "ai"
    SOURCE_RULE = "rule"
    SOURCE_CHOICES = [
        (SOURCE_AI, "AI-assisted (Gemini)"),
        (SOURCE_RULE, "Rule-based fallback"),
    ]
    STATUS_DRAFT = "draft"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="sprint_plans"
    )
    goals = models.TextField(blank=True)
    duration_days = models.PositiveIntegerField(default=14)
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default=SOURCE_RULE)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    # The validated plan: {objectives, assignments: [{task_id, developer_id,
    # estimated_hours}], blockers, unassigned: [{task_id, reason}],
    # dropped: [{task_id, reason}], workload: {developer_id: hours}}.
    plan_json = models.JSONField(default=dict, blank=True)
    sprint = models.ForeignKey(
        Sprint, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="source_plans",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sprint_plans_created",
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sprint_plans_decided",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):  # pragma: no cover - admin display
        return f"Sprint plan for {self.project.name} ({self.source}, {self.status})"
