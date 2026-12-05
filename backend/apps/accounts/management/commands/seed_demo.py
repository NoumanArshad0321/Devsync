"""
Demo-only seed data for DevSync 2.0.

Creates a small fictional team so the API can be explored and
demonstrated without typing data by hand:
  * Organisation "DevSync Demo"
  * Users: admin / manager / dev1 / dev2 (password: DemoPass123!)
  * Project "Website Redesign" with a milestone and 6 tasks,
    including one overdue task, one blocked task and a dependency,
    plus comments and time entries.

DEMO DATA ONLY — never run this against a production database, and
never use these credentials anywhere real. Safe to run twice: it
skips users / organisations that already exist.
"""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import Organization, OrganizationMembership
from apps.projects.models import Milestone, Project, ProjectMember
from apps.tasks.models import Comment, Task, TaskDependency, TimeEntry

User = get_user_model()
DEMO_PASSWORD = "DemoPass123!"


class Command(BaseCommand):
    help = "Seed demo-only data (organisation, users, one project, tasks)."

    @transaction.atomic
    def handle(self, *args, **options):
        users = {}
        for username, first_name in [
            ("admin", "Ayesha"), ("manager", "Bilal"),
            ("dev1", "Sara"), ("dev2", "Omar"),
        ]:
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={"email": f"{username}@demo.dev", "first_name": first_name},
            )
            if not user.check_password(DEMO_PASSWORD):
                user.set_password(DEMO_PASSWORD)
                user.save()
            users[username] = user

        org, _ = Organization.objects.get_or_create(
            name="DevSync Demo", defaults={"created_by": users["admin"]}
        )
        for username, role in [
            ("admin", "admin"), ("manager", "manager"),
            ("dev1", "developer"), ("dev2", "developer"),
        ]:
            OrganizationMembership.objects.get_or_create(
                organization=org, user=users[username], defaults={"role": role}
            )

        project, _ = Project.objects.get_or_create(
            organization=org, name="Website Redesign",
            defaults={"description": "Demo project for DevSync 2.0.",
                      "status": "active", "created_by": users["manager"]},
        )
        for username, role in [("manager", "manager"), ("dev1", "developer"), ("dev2", "developer")]:
            ProjectMember.objects.get_or_create(
                project=project, user=users[username], defaults={"role": role}
            )

        Milestone.objects.get_or_create(
            project=project, title="Beta launch",
            defaults={"due_date": date.today() + timedelta(days=14)},
        )

        if project.tasks.count() == 0:
            yesterday = date.today() - timedelta(days=1)
            next_week = date.today() + timedelta(days=7)
            tasks = {
                "auth": Task.objects.create(
                    project=project, title="Build login page", status="completed",
                    priority="high", assignee=users["dev1"], reporter=users["manager"],
                    estimated_hours=8, due_date=next_week),
                "api": Task.objects.create(
                    project=project, title="Build tasks API", status="in_progress",
                    priority="high", assignee=users["dev1"], reporter=users["manager"],
                    estimated_hours=12, due_date=next_week),
                "board": Task.objects.create(
                    project=project, title="Build Kanban board", status="todo",
                    priority="medium", assignee=users["dev2"], reporter=users["manager"],
                    estimated_hours=10, due_date=next_week),
                "overdue": Task.objects.create(
                    project=project, title="Write API documentation", status="todo",
                    priority="medium", assignee=users["dev2"], reporter=users["manager"],
                    estimated_hours=4, due_date=yesterday),
                "blocked": Task.objects.create(
                    project=project, title="Connect payment gateway", status="blocked",
                    priority="critical", assignee=users["dev2"], reporter=users["manager"],
                    estimated_hours=6, due_date=next_week),
                "tests": Task.objects.create(
                    project=project, title="Write backend tests", status="in_review",
                    priority="medium", assignee=users["dev1"], reporter=users["manager"],
                    estimated_hours=5, due_date=next_week),
            }
            TaskDependency.objects.get_or_create(
                task=tasks["board"], depends_on_task=tasks["api"],
                defaults={"type": "blocks"},
            )
            Comment.objects.create(
                task=tasks["api"], author=users["dev1"],
                body="API is halfway done — auth endpoints are working.",
            )
            TimeEntry.objects.create(task=tasks["auth"], user=users["dev1"], hours=7.5, note="Login UI + JWT")
            TimeEntry.objects.create(task=tasks["api"], user=users["dev1"], hours=4, note="Task endpoints")

        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Log in as manager / DemoPass123! "
            "(or admin / dev1 / dev2 with the same password)."
        ))
