"""
Intelligence endpoints (Phase 4).

Permission summary (enforced here, on the backend):
  * Risk: any project member can view / trigger an analysis.
    Analysing only reads the project's real rows and stores the
    result — it changes no task, so members may run it.
  * Risk config: organisation members can view; only org admins /
    managers can change the weights.
  * Workload: recommendations are a manager's tool — only project
    managers can request them, approve them or reject them.
    Approving is the ONLY way an assignment is created.
"""
from decimal import Decimal, InvalidOperation

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Organization
from apps.accounts.permissions import can_manage_project, get_org_role
from apps.common.models import log_activity
from apps.projects.mixins import ProjectScopedMixin
from apps.tasks.models import Task

from .models import RiskAssessment, RiskConfiguration, WorkloadRecommendation
from .risk import analyze_project
from .serializers import (
    RiskAssessmentSerializer,
    RiskConfigurationSerializer,
    WorkloadRecommendationSerializer,
)
from .workload import candidate_stats, rank_candidates


class _ProjectIntelligenceMixin(ProjectScopedMixin):
    """ProjectScopedMixin + a manager-only guard for workload views."""

    def _check_manager(self, project):
        if not can_manage_project(self.request.user, project):
            raise PermissionDenied("Only a project manager can do this.")


class RiskAnalyzeView(_ProjectIntelligenceMixin, APIView):
    """POST /projects/{id}/risk/analyze/ — compute and store an assessment."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, project_pk=None):
        project = self.get_project()
        # The previous assessment decides whether this is a NEW high-risk
        # alert: only crossing INTO High notifies the managers, so
        # re-running the analysis on an already-high project does not
        # spam them every time.
        previous = project.risk_assessments.first()
        assessment = analyze_project(project, request.user)
        if (
            assessment.category == RiskAssessment.CATEGORY_HIGH
            and (previous is None or previous.category != RiskAssessment.CATEGORY_HIGH)
        ):
            from apps.notifications.services import notify
            from apps.projects.models import ProjectMember

            for member in ProjectMember.objects.filter(
                project=project, role=ProjectMember.ROLE_MANAGER
            ).select_related("user"):
                notify(
                    member.user, "high_risk",
                    f"High risk: {project.name} scored {assessment.score}/100",
                    "The latest risk analysis crossed into High. "
                    + "; ".join(assessment.problems[:2]),
                    link=f"/projects/{project.id}/risk",
                )
        log_activity(
            request.user, "risk.analyzed", assessment, project=project,
            details={"score": assessment.score, "category": assessment.category},
        )
        return Response(
            RiskAssessmentSerializer(assessment).data, status=status.HTTP_201_CREATED
        )


class RiskLatestView(_ProjectIntelligenceMixin, APIView):
    """GET /projects/{id}/risk/latest/ — the newest assessment, if any."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_pk=None):
        project = self.get_project()
        assessment = project.risk_assessments.prefetch_related("factors").first()
        if assessment is None:
            return Response(
                {"project": project.id, "assessment": None,
                 "message": "No risk analysis has been run for this project yet."}
            )
        return Response(RiskAssessmentSerializer(assessment).data)


class RiskHistoryView(_ProjectIntelligenceMixin, APIView):
    """GET /projects/{id}/risk/history/ — every assessment, newest first."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_pk=None):
        project = self.get_project()
        assessments = project.risk_assessments.prefetch_related("factors").all()
        return Response({
            "project": project.id,
            "count": assessments.count(),
            "results": RiskAssessmentSerializer(assessments, many=True).data,
        })


class RiskConfigurationView(APIView):
    """GET / PATCH /organizations/{id}/risk-configuration/.

    Weights live per organisation. PATCH is org admin/manager only,
    and the serializer + model both enforce that weights sum to 100.
    Changing them never rewrites past assessments (see models.py).
    """

    permission_classes = [permissions.IsAuthenticated]

    def _get_org(self, request, org_pk):
        org = get_object_or_404(Organization, pk=org_pk)
        if get_org_role(request.user, org) is None:
            from django.http import Http404

            raise Http404("Organization not found.")
        return org

    def get(self, request, org_pk=None):
        org = self._get_org(request, org_pk)
        config, _ = RiskConfiguration.objects.get_or_create(organization=org)
        return Response(RiskConfigurationSerializer(config).data)

    def patch(self, request, org_pk=None):
        org = self._get_org(request, org_pk)
        if get_org_role(request.user, org) not in ("admin", "manager"):
            raise PermissionDenied("Only an organisation admin or manager can change risk weights.")
        config, _ = RiskConfiguration.objects.get_or_create(organization=org)
        serializer = RiskConfigurationSerializer(config, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class WorkloadSummaryView(_ProjectIntelligenceMixin, APIView):
    """GET /projects/{id}/workload/ — one row per project member.

    Real numbers only: open tasks, assigned hours, capacity, free
    hours, completed / on-time counts. This is the workload page's
    data; it never ranks or judges anyone.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_pk=None):
        from apps.projects.models import ProjectMember

        project = self.get_project()
        rows = []
        for member in ProjectMember.objects.filter(project=project).select_related("user"):
            stats = candidate_stats(member.user, project)
            rows.append({
                "user_id": member.user.id,
                "username": member.user.username,
                "role": member.role,
                "skills": stats["skills"],
                "capacity_hours": stats["capacity_hours"],
                "open_task_count": stats["open_task_count"],
                "assigned_hours": stats["assigned_hours"],
                "available_hours": stats["available_hours"],
                "utilisation": (
                    round(stats["assigned_hours"] / stats["capacity_hours"], 4)
                    if stats["capacity_hours"] else 0
                ),
                "completed_count": stats["completed_count"],
                "on_time_count": stats["on_time_count"],
            })
        return Response({"project": project.id, "results": rows})


class WorkloadRecommendView(_ProjectIntelligenceMixin, APIView):
    """POST /projects/{id}/workload/recommend/ — top 3 candidates.

    Body: {"task_id": 12} for an existing task, or
    {"title": "...", "estimated_hours": 8, "required_skills": ["react"]}
    for a not-yet-created task. Each returned candidate is stored as a
    pending WorkloadRecommendation, ready for approve / reject.
    """

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, project_pk=None):
        project = self.get_project()
        self._check_manager(project)
        task = None
        title = request.data.get("title", "")
        required_skills = request.data.get("required_skills")
        try:
            estimated_hours = Decimal(str(request.data.get("estimated_hours", "0") or "0"))
        except (InvalidOperation, ValueError):
            raise ValidationError({"estimated_hours": "Estimated hours must be a number."})
        if estimated_hours < 0:
            raise ValidationError({"estimated_hours": "Estimated hours cannot be negative."})
        if request.data.get("task_id") is not None:
            task = get_object_or_404(Task, pk=request.data.get("task_id"), project=project)
            title = task.title
            estimated_hours = task.estimated_hours or Decimal("0")
            required_skills = None  # Let the engine read the task's own text.

        ranked, excluded = rank_candidates(
            project, task=task, title=title,
            estimated_hours=estimated_hours, required_skills=required_skills,
        )
        created = []
        for candidate in ranked:
            rec = WorkloadRecommendation.objects.create(
                project=project,
                task=task,
                recommended_user_id=candidate["user_id"],
                requested_by=request.user,
                reason_json={
                    "task_title": title,
                    "estimated_hours": float(estimated_hours),
                    "required_skills": required_skills or [],
                    "suitability": candidate["suitability"],
                    "skill_match": candidate["skill_match"],
                    "available_capacity": candidate["available_capacity"],
                    "on_time_rate": candidate["on_time_rate"],
                    "load_balance": candidate["load_balance"],
                    "open_task_count": candidate["open_task_count"],
                    "assigned_hours": candidate["assigned_hours"],
                    "available_hours": candidate["available_hours"],
                    "matched_skills": candidate["matched_skills"],
                    "explanation": candidate["explanation"],
                },
            )
            created.append(rec)
        return Response({
            "project": project.id,
            "task": task.id if task else None,
            "task_title": title,
            "estimated_hours": float(estimated_hours),
            "required_skills": required_skills or [],
            "recommendations": WorkloadRecommendationSerializer(created, many=True).data,
            "excluded": excluded,
        }, status=status.HTTP_201_CREATED)


class WorkloadRecommendationViewSet(viewsets.ModelViewSet):
    """Approve / reject a recommendation. List is project-filtered.

    Approve is the ONLY place an assignment is created: it sets the
    task's assignee to the recommended developer. For a new (uncreated)
    task there is nothing to assign yet — approval just records the
    decision, and the frontend creates the task with that assignee.
    """

    serializer_class = WorkloadRecommendationSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "delete"]

    def get_queryset(self):
        user = self.request.user
        qs = WorkloadRecommendation.objects.select_related(
            "project", "task", "recommended_user"
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            qs = qs.filter(project_id=project_id)
        # A user only sees recommendations for projects they belong to.
        from apps.accounts.permissions import can_view_project

        visible = [rec for rec in qs if can_view_project(user, rec.project)]
        # Keep it a queryset-free list only when filtering by visibility;
        # simpler and safe at this scale — return the filtered ids.
        return qs.filter(pk__in=[rec.pk for rec in visible])

    def _check_manager(self, rec):
        if not can_manage_project(self.request.user, rec.project):
            raise PermissionDenied("Only a project manager can decide on recommendations.")

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        rec = self.get_object()
        self._check_manager(rec)
        if rec.status != WorkloadRecommendation.STATUS_PENDING:
            raise ValidationError({"status": f"This recommendation is already {rec.status}."})
        rec.status = WorkloadRecommendation.STATUS_APPROVED
        rec.decided_by = request.user
        rec.decided_at = timezone.now()
        rec.save()
        if rec.task is not None:
            rec.task.assignee = rec.recommended_user
            rec.task.save()
            log_activity(
                request.user, "workload.recommendation_approved", rec.task,
                project=rec.project,
                details={"assignee": rec.recommended_user.username},
            )
            # Approval created an assignment: tell the developer.
            from apps.notifications.services import notify

            if rec.recommended_user_id != request.user.id:
                notify(
                    rec.recommended_user, "task_assigned",
                    f"Task assigned: {rec.task.title}",
                    f"{request.user.username} approved a workload recommendation "
                    f"assigning '{rec.task.title}' to you in {rec.project.name}.",
                    link=f"/projects/{rec.project_id}/tasks/{rec.task_id}",
                )
        return Response(WorkloadRecommendationSerializer(rec).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        rec = self.get_object()
        self._check_manager(rec)
        if rec.status != WorkloadRecommendation.STATUS_PENDING:
            raise ValidationError({"status": f"This recommendation is already {rec.status}."})
        rec.status = WorkloadRecommendation.STATUS_REJECTED
        rec.decided_by = request.user
        rec.decided_at = timezone.now()
        reason = request.data.get("reason")
        if reason:
            rec.reason_json = {**rec.reason_json, "rejection_reason": str(reason)}
        rec.save()
        return Response(WorkloadRecommendationSerializer(rec).data)
