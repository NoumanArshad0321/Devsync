"""
Sprint endpoints (Phase 5).

Permission summary (enforced here, on the backend):
  * View sprints / reports / plans: any project member.
  * Create / edit sprints, add tasks, plan with AI, approve a plan:
    project managers only. Approval is the ONLY thing that creates
    a sprint from a draft plan and assigns its tasks.
  * Starting / completing a sprint notifies every project member
    (see apps/notifications) — a status change is an event, not a
    silent edit.
"""
from datetime import date, timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.permissions import can_manage_project
from apps.common.models import log_activity
from apps.notifications.services import notify
from apps.projects.mixins import ProjectScopedMixin
from apps.projects.models import ProjectMember
from apps.tasks.models import Task

from .models import Sprint, SprintPlan, SprintTask
from .planner import make_plan
from .serializers import SprintPlanSerializer, SprintSerializer, SprintTaskSerializer


class SprintViewSet(ProjectScopedMixin, viewsets.ModelViewSet):
    """CRUD on /projects/{id}/sprints/ + task membership + report."""

    serializer_class = SprintSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if "project_pk" in self.kwargs:
            return self.get_project().sprints.prefetch_related(
                "sprint_tasks__task__assignee"
            )
        # Flat /sprints/{id}/ routes (see urls.py): only sprints in
        # projects the user can see — same visibility rule as tasks.
        from django.db.models import Q

        from apps.accounts.models import OrganizationMembership

        admin_org_ids = OrganizationMembership.objects.filter(
            user=self.request.user, role="admin"
        ).values("organization_id")
        member_ids = ProjectMember.objects.filter(user=self.request.user).values("project_id")
        return Sprint.objects.filter(
            Q(project_id__in=member_ids) | Q(project__organization_id__in=admin_org_ids)
        ).prefetch_related("sprint_tasks__task__assignee")

    def perform_create(self, serializer):
        project = self.get_project()
        if not can_manage_project(self.request.user, project):
            raise PermissionDenied("Only a project manager can create sprints.")
        try:
            sprint = serializer.save(project=project, created_by=self.request.user)
        except DjangoValidationError as exc:
            # The model's one-active-sprint rule raises a Django
            # ValidationError; the API must answer 400, not 500.
            raise ValidationError(
                {"non_field_errors": exc.messages if hasattr(exc, "messages") else [str(exc)]}
            ) from exc
        log_activity(self.request.user, "sprint.created", sprint, project=project,
                     details={"name": sprint.name})

    def perform_update(self, serializer):
        sprint = self.get_object()
        if not can_manage_project(self.request.user, sprint.project):
            raise PermissionDenied("Only a project manager can edit sprints.")
        old_status = sprint.status
        try:
            sprint = serializer.save()
        except DjangoValidationError as exc:
            raise ValidationError(
                {"non_field_errors": exc.messages if hasattr(exc, "messages") else [str(exc)]}
            ) from exc
        if sprint.status != old_status:
            self._notify_status_change(sprint, old_status)
        log_activity(self.request.user, "sprint.updated", sprint, project=sprint.project,
                     details={"status": sprint.status})

    def perform_destroy(self, instance):
        if not can_manage_project(self.request.user, instance.project):
            raise PermissionDenied("Only a project manager can delete sprints.")
        instance.delete()

    def _notify_status_change(self, sprint, old_status):
        """Tell every member when a sprint starts or finishes."""
        if sprint.status == Sprint.STATUS_ACTIVE and old_status != Sprint.STATUS_ACTIVE:
            notif_type, verb = "sprint_started", "started"
        elif sprint.status == Sprint.STATUS_COMPLETED and old_status != Sprint.STATUS_COMPLETED:
            notif_type, verb = "sprint_completed", "completed"
        else:
            return
        for member in ProjectMember.objects.filter(project=sprint.project).select_related("user"):
            notify(
                member.user, notif_type,
                f"Sprint {verb}: {sprint.name}",
                f"The sprint '{sprint.name}' in {sprint.project.name} has {verb}.",
                link=f"/projects/{sprint.project_id}/sprints",
            )

    @action(detail=True, methods=["post"], url_path="tasks")
    def add_task(self, request, project_pk=None, pk=None):
        """POST /sprints/{id}/tasks/ {"task_id": 12} — manager only."""
        sprint = self.get_object()
        if not can_manage_project(request.user, sprint.project):
            raise PermissionDenied("Only a project manager can add tasks to a sprint.")
        task = get_object_or_404(Task, pk=request.data.get("task_id"), project=sprint.project)
        membership, created = SprintTask.objects.get_or_create(sprint=sprint, task=task)
        if not created:
            raise ValidationError({"task_id": "This task is already in the sprint."})
        return Response(SprintTaskSerializer(membership).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path="tasks/(?P<task_id>[^/.]+)")
    def remove_task(self, request, project_pk=None, pk=None, task_id=None):
        sprint = self.get_object()
        if not can_manage_project(request.user, sprint.project):
            raise PermissionDenied("Only a project manager can remove tasks from a sprint.")
        membership = get_object_or_404(SprintTask, sprint=sprint, task_id=task_id)
        membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"], url_path="report")
    def report(self, request, project_pk=None, pk=None):
        """GET /sprints/{id}/report/ — completed vs pending, progress."""
        sprint = self.get_object()
        memberships = sprint.sprint_tasks.select_related("task")
        tasks = [m.task for m in memberships]
        today = timezone.now().date()
        completed = [t for t in tasks if t.status == Task.STATUS_COMPLETED]
        overdue = [
            t for t in tasks
            if t.status != Task.STATUS_COMPLETED and t.due_date and t.due_date < today
        ]
        return Response({
            "sprint": SprintSerializer(sprint).data,
            "total_tasks": len(tasks),
            "completed_tasks": len(completed),
            "pending_tasks": len(tasks) - len(completed),
            "overdue_tasks": len(overdue),
            "progress_percent": sprint.progress_percent,
            "days_remaining": (
                (sprint.end_date - today).days if sprint.end_date else None
            ),
            "tasks": [
                {"id": t.id, "title": t.title, "status": t.status,
                 "assignee_username": t.assignee.username if t.assignee else None,
                 "estimated_hours": float(t.estimated_hours or 0),
                 "actual_hours": float(t.actual_hours or 0)}
                for t in tasks
            ],
        })


class SprintPlanView(ProjectScopedMixin, viewsets.ViewSet):
    """AI sprint planning: draft a plan, then approve it into a sprint."""

    permission_classes = [permissions.IsAuthenticated]

    def _get_plan(self):
        plan = get_object_or_404(SprintPlan, pk=self.kwargs.get("pk"))
        # A plan belongs to a project the user must be able to see.
        from django.http import Http404

        from apps.accounts.permissions import can_view_project

        if not can_view_project(self.request.user, plan.project):
            raise Http404("Sprint plan not found.")
        return plan

    def create(self, request, project_pk=None):
        """POST /projects/{id}/sprints/plan-ai/ — returns a DRAFT plan.

        Body: {"duration_days": 14, "goals": "...", "developer_ids": [1, 2]}.
        Nothing is created except the draft itself; no sprint, no
        assignments. Gemini is tried first; any failure falls back to
        the rule-based planner and the response says so honestly.
        """
        project = self.get_project()
        if not can_manage_project(request.user, project):
            raise PermissionDenied("Only a project manager can plan a sprint.")
        try:
            duration = int(request.data.get("duration_days", 14))
        except (TypeError, ValueError):
            raise ValidationError({"duration_days": "Duration must be a number of days."})
        if duration <= 0 or duration > 90:
            raise ValidationError({"duration_days": "Duration must be between 1 and 90 days."})
        goals = str(request.data.get("goals", "") or "")
        developer_ids = request.data.get("developer_ids")
        if developer_ids is not None:
            try:
                developer_ids = [int(d) for d in developer_ids]
            except (TypeError, ValueError):
                raise ValidationError({"developer_ids": "Developer ids must be numbers."})
        plan_dict, source = make_plan(
            project, goals=goals, duration_days=duration, developer_ids=developer_ids
        )
        plan = SprintPlan.objects.create(
            project=project, goals=goals, duration_days=duration,
            source=source, plan_json=plan_dict, created_by=request.user,
        )
        return Response(SprintPlanSerializer(plan).data, status=status.HTTP_201_CREATED)

    def list(self, request, project_pk=None):
        project = self.get_project()
        plans = project.sprint_plans.select_related("created_by", "decided_by")
        return Response(SprintPlanSerializer(plans, many=True).data)

    def retrieve(self, request, project_pk=None, pk=None):
        return Response(SprintPlanSerializer(self._get_plan()).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, project_pk=None, pk=None):
        """Approve a draft: creates the sprint and assigns its tasks.

        This is the ONLY place a plan becomes real work. The sprint
        starts as "planned" (the manager starts it when ready).
        """
        plan = self._get_plan()
        if not can_manage_project(request.user, plan.project):
            raise PermissionDenied("Only a project manager can approve a sprint plan.")
        if plan.status != SprintPlan.STATUS_DRAFT:
            raise ValidationError({"status": f"This plan is already {plan.status}."})
        name = str(request.data.get("name") or f"Sprint — {plan.project.name}")
        start = request.data.get("start_date")
        start_date = date.fromisoformat(start) if start else date.today()
        sprint = Sprint.objects.create(
            project=plan.project, name=name,
            goal="\n".join(plan.plan_json.get("objectives", [])),
            start_date=start_date,
            end_date=start_date + timedelta(days=plan.duration_days),
            status=Sprint.STATUS_PLANNED,
            created_by=request.user,
        )
        for item in plan.plan_json.get("assignments", []):
            task = Task.objects.filter(pk=item["task_id"], project=plan.project).first()
            if task is None:
                continue
            SprintTask.objects.get_or_create(sprint=sprint, task=task)
            if item.get("developer_id"):
                task.assignee_id = item["developer_id"]
                task.save(update_fields=["assignee", "updated_at"])
        plan.status = SprintPlan.STATUS_APPROVED
        plan.sprint = sprint
        plan.decided_by = request.user
        plan.decided_at = timezone.now()
        plan.save()
        log_activity(request.user, "sprint.plan_approved", sprint, project=plan.project,
                     details={"source": plan.source, "tasks": len(plan.plan_json.get("assignments", []))})
        for member in ProjectMember.objects.filter(project=plan.project).select_related("user"):
            notify(
                member.user, "sprint_started",
                f"Sprint planned: {sprint.name}",
                f"A sprint was planned for {plan.project.name} ({len(plan.plan_json.get('assignments', []))} tasks).",
                link=f"/projects/{plan.project_id}/sprints",
            )
        return Response(SprintPlanSerializer(plan).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, project_pk=None, pk=None):
        plan = self._get_plan()
        if not can_manage_project(request.user, plan.project):
            raise PermissionDenied("Only a project manager can reject a sprint plan.")
        if plan.status != SprintPlan.STATUS_DRAFT:
            raise ValidationError({"status": f"This plan is already {plan.status}."})
        plan.status = SprintPlan.STATUS_REJECTED
        plan.decided_by = request.user
        plan.decided_at = timezone.now()
        plan.save()
        return Response(SprintPlanSerializer(plan).data)
