"""Deadline reminders (Phase 5).

Run from cron, e.g. once a day:
    python manage.py check_deadlines

For every open task due within 2 days (or already overdue) it
notifies the assignee once per day — `notify_once_per_day` is what
stops a daily cron job from spamming the same person about the
same task. This is a management command, not a Celery beat job:
Celery is not set up in this codebase yet (see PROGRESS.md).
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.notifications.services import notify_once_per_day
from apps.tasks.models import Task


class Command(BaseCommand):
    help = "Notify assignees about tasks due soon or overdue (once per task per day)."

    def handle(self, *args, **options):
        today = timezone.now().date()
        soon = today + timedelta(days=2)
        created = 0
        open_tasks = Task.objects.exclude(status=Task.STATUS_COMPLETED).select_related(
            "assignee", "project"
        )
        for task in open_tasks:
            if task.assignee_id is None or task.due_date is None:
                continue
            link = f"/projects/{task.project_id}/tasks/{task.id}"
            if task.due_date < today:
                made = notify_once_per_day(
                    task.assignee, "overdue",
                    f"Overdue: {task.title}",
                    f"'{task.title}' in {task.project.name} was due on {task.due_date}.",
                    link=link,
                )
            elif task.due_date <= soon:
                made = notify_once_per_day(
                    task.assignee, "deadline_reminder",
                    f"Due soon: {task.title}",
                    f"'{task.title}' in {task.project.name} is due on {task.due_date}.",
                    link=link,
                )
            else:
                made = None
            if made is not None:
                created += 1
        self.stdout.write(self.style.SUCCESS(f"Created {created} deadline notification(s)."))
