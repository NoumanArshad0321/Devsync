"""
Tasks: Task, SubTask, TaskDependency, Comment, TimeEntry.

Key rules:
  * `Task.actual_hours` is never typed in by hand. It is the sum of
    the task's TimeEntry rows, recomputed whenever a time entry is
    saved or deleted.
  * A TaskDependency must never create a cycle (A depends on B,
    B depends on A). `would_create_cycle` checks this before saving.
  * `completed_at` is set automatically when a task becomes completed.
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class Task(models.Model):
    STATUS_BACKLOG = "backlog"
    STATUS_TODO = "todo"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_IN_REVIEW = "in_review"
    STATUS_COMPLETED = "completed"
    STATUS_BLOCKED = "blocked"
    STATUS_CHOICES = [
        (STATUS_BACKLOG, "Backlog"),
        (STATUS_TODO, "To Do"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_IN_REVIEW, "In Review"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_BLOCKED, "Blocked"),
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

    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="tasks"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_BACKLOG)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tasks",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reported_tasks",
    )
    estimated_hours = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0"))
    # Denormalised sum of TimeEntry.hours — maintained by TimeEntry.save/delete.
    actual_hours = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0"))
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "status"]),
            models.Index(fields=["assignee", "status"]),
            models.Index(fields=["due_date"]),
        ]

    def save(self, *args, **kwargs):
        if self.status == self.STATUS_COMPLETED and self.completed_at is None:
            self.completed_at = timezone.now()
        elif self.status != self.STATUS_COMPLETED:
            self.completed_at = None
        super().save(*args, **kwargs)

    def recalculate_actual_hours(self):
        """Recompute actual_hours from time entries. Called by TimeEntry."""
        total = self.time_entries.aggregate(total=Sum("hours"))["total"] or Decimal("0")
        Task.objects.filter(pk=self.pk).update(actual_hours=total)
        self.actual_hours = total

    @property
    def is_overdue(self):
        return (
            self.due_date is not None
            and self.due_date < timezone.now().date()
            and self.status != self.STATUS_COMPLETED
        )

    def __str__(self):  # pragma: no cover - admin display
        return self.title


class SubTask(models.Model):
    STATUS_TODO = "todo"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_COMPLETED = "completed"
    STATUS_CHOICES = [
        (STATUS_TODO, "To Do"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_COMPLETED, "Completed"),
    ]

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="subtasks")
    title = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_TODO)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_subtasks",
    )
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.title} ({self.task.title})"


def would_create_cycle(task, depends_on):
    """True if adding 'task depends on depends_on' would create a cycle.

    Walk the dependency graph starting at depends_on: if we can reach
    `task` by following 'depends on' links, the new link closes a loop.
    """
    if task.pk is not None and task.pk == depends_on.pk:
        return True
    seen = set()
    stack = [depends_on]
    while stack:
        current = stack.pop()
        if current.pk in seen:
            continue
        seen.add(current.pk)
        if task.pk is not None and current.pk == task.pk:
            return True
        stack.extend(
            dep.depends_on_task for dep in current.dependencies.select_related("depends_on_task")
        )
    return False


class TaskDependency(models.Model):
    """'task depends on depends_on_task'. Type describes the relationship."""

    TYPE_BLOCKS = "blocks"
    TYPE_IS_BLOCKED_BY = "is_blocked_by"
    TYPE_RELATES_TO = "relates_to"
    TYPE_CHOICES = [
        (TYPE_BLOCKS, "Blocks"),
        (TYPE_IS_BLOCKED_BY, "Is blocked by"),
        (TYPE_RELATES_TO, "Relates to"),
    ]

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="dependencies")
    depends_on_task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name="dependents"
    )
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_BLOCKS)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("task", "depends_on_task")
        ordering = ["created_at"]

    def clean(self):
        if self.task.project_id != self.depends_on_task.project_id:
            raise ValidationError("A task can only depend on tasks in the same project.")
        if would_create_cycle(self.task, self.depends_on_task):
            raise ValidationError("This dependency would create a cycle.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.task.title} depends on {self.depends_on_task.title}"


class Comment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="task_comments"
    )
    body = models.TextField()
    mentions = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="mentioned_in_comments"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):  # pragma: no cover - admin display
        return f"Comment by {self.author.username} on {self.task.title}"


class TimeEntry(models.Model):
    """Hours logged against a task. Saving/deleting one updates
    the parent task's actual_hours automatically."""

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="time_entries")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="time_entries"
    )
    hours = models.DecimalField(max_digits=5, decimal_places=2)
    date = models.DateField(default=timezone.localdate)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.task.recalculate_actual_hours()

    def delete(self, *args, **kwargs):
        task = self.task
        super().delete(*args, **kwargs)
        task.recalculate_actual_hours()

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.hours}h by {self.user.username} on {self.task.title}"
