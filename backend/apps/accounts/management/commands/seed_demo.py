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
from apps.requirements.models import Requirement, TaskRequirement
from apps.tasks.models import Comment, Task, TaskDependency, TimeEntry

User = get_user_model()
DEMO_PASSWORD = "DemoPass123!"


class Command(BaseCommand):
    help = "Seed demo-only data (organisation, users, one project, tasks)."

    @transaction.atomic
    def handle(self, *args, **options):
        # Defined up here (not inside a conditional) because the
        # Phase 4 seed blocks below also use them — even on a second
        # run, when the Phase 2 tasks already exist.
        yesterday = date.today() - timedelta(days=1)
        next_week = date.today() + timedelta(days=7)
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

        # --- Phase 5: a sprint for the Website Redesign project ---
        # "Sprint 1 — Beta" is active with 4 tasks, 1 completed, so its
        # deviation is 1 - 1/4 = 0.75 — this is what the risk engine's
        # sprint factor now measures for real (docs/risk-engine.md).
        from apps.sprints.models import Sprint, SprintTask

        sprint, _ = Sprint.objects.get_or_create(
            project=project, name="Sprint 1 — Beta",
            defaults={
                "goal": "Ship the login page and the tasks API.",
                "start_date": date.today() - timedelta(days=3),
                "end_date": date.today() + timedelta(days=11),
                "status": "active",
                "created_by": users["manager"],
            },
        )
        for title in ["Build login page", "Build tasks API", "Build Kanban board", "Write backend tests"]:
            task = project.tasks.filter(title=title).first()
            if task is not None:
                SprintTask.objects.get_or_create(sprint=sprint, task=task)

        # --- Phase 4: developer skills (used by the workload engine) ---
        users["dev1"].profile.skills = ["python", "django", "react"]
        users["dev1"].profile.save()
        users["dev2"].profile.skills = ["react", "typescript", "design"]
        users["dev2"].profile.save()

        # --- Phase 4: requirements for the Website Redesign project ---
        # REQ-004 has NO linked task on purpose: it is the orphan the
        # traceability matrix must flag.
        if project.requirements.count() == 0:
            by_title = {t.title: t for t in project.tasks.all()}
            reqs = [
                ("Users can log in with username and password", "functional", "high", "approved",
                 by_title.get("Build login page")),
                ("Kanban board shows tasks in six columns", "functional", "high", "approved",
                 by_title.get("Build Kanban board")),
                ("API documentation is available", "functional", "medium", "draft",
                 by_title.get("Write API documentation")),
                ("Payments are processed securely", "non_functional", "critical", "draft", None),
            ]
            for title, req_type, priority, status, task in reqs:
                req = Requirement.objects.create(
                    project=project, title=title, type=req_type,
                    priority=priority, status=status, created_by=users["manager"],
                )
                if task is not None:
                    TaskRequirement.objects.create(requirement=req, task=task)

        # --- Phase 4: a second, at-risk demo project ---
        # "Mobile App Launch" is deliberately unhealthy so the risk
        # dashboard has something real to show: 7 of 9 open tasks
        # overdue, 5 blocked, Sara carrying 40h vs Omar's 2h, and all
        # 4 dependencies pointing at late tasks.
        # Hand-computed score: 30*7/9 + 25*5/9 + 20*0.95 + 15*0 + 10*1
        #   = 23.33 + 13.89 + 19.00 + 0 + 10.00 = 66.22 -> 66, Medium.
        risky, _ = Project.objects.get_or_create(
            organization=org, name="Mobile App Launch",
            defaults={"description": "Demo project with real risk signals.",
                      "status": "active", "created_by": users["manager"]},
        )
        for username, role in [("manager", "manager"), ("dev1", "developer"), ("dev2", "developer")]:
            ProjectMember.objects.get_or_create(
                project=risky, user=users[username], defaults={"role": role}
            )
        if risky.tasks.count() == 0:
            risky_tasks = {}
            for title, status, assignee, est, due in [
                ("Design onboarding flow", "blocked", users["dev1"], 6, yesterday),
                ("Build payment screen", "blocked", users["dev1"], 6, yesterday),
                ("Fix crash on login", "todo", users["dev1"], 5, yesterday),
                ("Write release notes", "todo", users["dev1"], 4, yesterday),
                ("Add push notifications", "blocked", users["dev1"], 5, yesterday),
                ("Refactor API client", "in_progress", users["dev1"], 5, yesterday),
                ("Test on Android 14", "blocked", users["dev1"], 4, yesterday),
                ("Update app icon", "blocked", users["dev1"], 5, next_week),
                ("Write user guide", "todo", users["dev2"], 2, next_week),
            ]:
                risky_tasks[title] = Task.objects.create(
                    project=risky, title=title, status=status, assignee=assignee,
                    priority="high", reporter=users["manager"],
                    estimated_hours=est, due_date=due)
            Task.objects.create(
                project=risky, title="Set up project repo", status="completed",
                assignee=users["dev1"], reporter=users["manager"],
                estimated_hours=3, due_date=next_week)
            for task_title, depends_on_title in [
                ("Write user guide", "Design onboarding flow"),
                ("Update app icon", "Build payment screen"),
                ("Refactor API client", "Add push notifications"),
                ("Fix crash on login", "Test on Android 14"),
            ]:
                TaskDependency.objects.get_or_create(
                    task=risky_tasks[task_title],
                    depends_on_task=risky_tasks[depends_on_title],
                    defaults={"type": "blocks"},
                )
        if risky.requirements.count() == 0:
            Requirement.objects.create(
                project=risky, title="App opens in under 2 seconds",
                type="non_functional", priority="high", status="approved",
                created_by=users["manager"],
            )
            push_req = Requirement.objects.create(
                project=risky, title="Push notifications can be enabled",
                type="functional", priority="medium", status="draft",
                created_by=users["manager"],
            )
            push_task = risky.tasks.filter(title="Add push notifications").first()
            if push_task is not None:
                TaskRequirement.objects.create(requirement=push_req, task=push_task)
        # Idempotent link (also repairs databases seeded before the
        # link above existed): REQ-002 is implemented by the
        # "Add push notifications" task.
        push_req = risky.requirements.filter(title="Push notifications can be enabled").first()
        push_task = risky.tasks.filter(title="Add push notifications").first()
        if push_req is not None and push_task is not None:
            TaskRequirement.objects.get_or_create(requirement=push_req, task=push_task)

        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Log in as manager / DemoPass123! "
            "(or admin / dev1 / dev2 with the same password)."
        ))
