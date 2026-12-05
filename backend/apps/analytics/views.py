"""
Contribution analytics (Phase 5).

These are CONTRIBUTION INDICATORS, not a productivity score —
the response says so, and no single "productivity %" is computed
from task or commit counts (IMPLEMENTATION_PLAN.md §10.1). Every
number comes from real rows: tasks, time entries, sprint
memberships and validated GitHub links. The ?from= / ?to= dates
filter completed work by completion date; pending work is always
counted as of today.
"""
from datetime import date

from django.db.models import Sum
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projects.mixins import ProjectScopedMixin
from apps.projects.models import ProjectMember
from apps.tasks.models import Task


def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


class ContributionView(ProjectScopedMixin, APIView):
    """GET /projects/{id}/analytics/contributions/?developer=&from=&to="""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_pk=None):
        project = self.get_project()
        from_date = _parse_date(request.query_params.get("from"))
        to_date = _parse_date(request.query_params.get("to"))
        developer_id = request.query_params.get("developer")

        members = ProjectMember.objects.filter(project=project).select_related("user")
        if developer_id:
            members = members.filter(user_id=developer_id)

        results = []
        for member in members:
            user = member.user
            tasks = Task.objects.filter(project=project, assignee=user)
            completed = tasks.filter(status=Task.STATUS_COMPLETED)
            if from_date:
                completed = completed.filter(completed_at__date__gte=from_date)
            if to_date:
                completed = completed.filter(completed_at__date__lte=to_date)
            completed_count = completed.count()
            # Delayed = finished after its due date, plus open tasks
            # that are already overdue. Both are real, dated facts.
            delayed = 0
            for task in completed:
                if task.due_date and task.completed_at and task.completed_at.date() > task.due_date:
                    delayed += 1
            open_tasks = tasks.exclude(status=Task.STATUS_COMPLETED)
            overdue_open = sum(1 for t in open_tasks if t.is_overdue)
            delayed += overdue_open

            estimated = tasks.aggregate(total=Sum("estimated_hours"))["total"] or 0
            actual = tasks.aggregate(total=Sum("actual_hours"))["total"] or 0
            sprint_tasks = tasks.filter(sprint_memberships__sprint__project=project).distinct()
            sprint_completed = sprint_tasks.filter(status=Task.STATUS_COMPLETED).count()
            # GitHub activity counts links on tasks ASSIGNED to this
            # developer (not links they happened to create) — so a
            # manager linking a developer's PR credits the developer.
            from apps.github_integration.models import TaskGitHubLink

            links = TaskGitHubLink.objects.filter(task__project=project, task__assignee=user)
            prs = links.filter(kind="pr").count()
            prs_merged = links.filter(kind="pr", state="merged").count()
            issues_closed = links.filter(kind="issue", state="closed").count()
            results.append({
                "user_id": user.id,
                "username": user.username,
                "role": member.role,
                "tasks_completed": completed_count,
                "tasks_pending": open_tasks.count(),
                "tasks_delayed": delayed,
                "prs_linked": prs,
                "prs_merged": prs_merged,
                "issues_resolved": issues_closed,
                "estimated_hours": float(estimated),
                "actual_hours": float(actual),
                "sprint_tasks": sprint_tasks.count(),
                "sprint_tasks_completed": sprint_completed,
            })
        return Response({
            "project": project.id,
            "from": str(from_date) if from_date else None,
            "to": str(to_date) if to_date else None,
            "note": (
                "Contribution indicators, not a productivity score: "
                "counts of completed work, linked GitHub activity and "
                "estimated vs actual hours. They describe what happened, "
                "not how good a developer is."
            ),
            "results": results,
        })
