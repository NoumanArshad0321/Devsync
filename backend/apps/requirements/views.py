"""
Requirement endpoints (Phase 4).

Permission summary (enforced here, on the backend):
  * View requirements / the traceability matrix: project members.
  * Create / edit / delete requirements, link / unlink tasks:
    project manager only. Developers read, they never edit the spec.
"""
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import can_manage_project
from apps.common.models import log_activity
from apps.projects.mixins import ProjectScopedMixin
from apps.tasks.models import Task

from .models import Requirement, TaskRequirement
from .serializers import RequirementSerializer, TaskRequirementSerializer


class RequirementViewSet(ProjectScopedMixin, viewsets.ModelViewSet):
    serializer_class = RequirementSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["type", "priority", "status"]
    search_fields = ["req_id", "title", "description"]
    ordering_fields = ["req_id", "created_at", "priority"]

    def get_queryset(self):
        return (
            self.get_project()
            .requirements.select_related("created_by")
            .prefetch_related("tasks")
        )

    def _check_manager(self, project):
        if not can_manage_project(self.request.user, project):
            raise PermissionDenied("Only a project manager can change requirements.")

    def perform_create(self, serializer):
        project = self.get_project()
        self._check_manager(project)
        requirement = serializer.save(project=project, created_by=self.request.user)
        log_activity(
            self.request.user, "requirement.created", requirement, project=project,
            details={"req_id": requirement.req_id, "title": requirement.title},
        )

    def perform_update(self, serializer):
        project = self.get_project()
        self._check_manager(project)
        requirement = serializer.save()
        # save() bumped version — record it so the change is auditable.
        log_activity(
            self.request.user, "requirement.updated", requirement, project=project,
            details={"req_id": requirement.req_id, "version": requirement.version},
        )

    def perform_destroy(self, instance):
        project = self.get_project()
        self._check_manager(project)
        log_activity(
            self.request.user, "requirement.deleted", instance, project=None,
            details={"req_id": instance.req_id, "title": instance.title},
        )
        instance.delete()

    @action(detail=True, methods=["post"], url_path="link-task")
    def link_task(self, request, project_pk=None, pk=None):
        """Link one task: POST {"task_id": 12}. Manager only."""
        project = self.get_project()
        self._check_manager(project)
        requirement = self.get_object()
        task = get_object_or_404(Task, pk=request.data.get("task_id"), project=project)
        link, created = TaskRequirement.objects.get_or_create(
            requirement=requirement, task=task
        )
        if not created:
            raise ValidationError({"task_id": "That task is already linked to this requirement."})
        log_activity(
            request.user, "requirement.task_linked", requirement, project=project,
            details={"req_id": requirement.req_id, "task": task.title},
        )
        return Response(TaskRequirementSerializer(link).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="unlink-task")
    def unlink_task(self, request, project_pk=None, pk=None):
        """Unlink one task: POST {"task_id": 12}. Manager only."""
        project = self.get_project()
        self._check_manager(project)
        requirement = self.get_object()
        task = get_object_or_404(Task, pk=request.data.get("task_id"), project=project)
        deleted, _ = TaskRequirement.objects.filter(
            requirement=requirement, task=task
        ).delete()
        if deleted == 0:
            raise ValidationError({"task_id": "That task is not linked to this requirement."})
        return Response(status=status.HTTP_204_NO_CONTENT)


class TraceabilityView(ProjectScopedMixin, APIView):
    """GET /projects/{id}/traceability/ — the Requirement Traceability Matrix.

    One row per requirement (its linked tasks included), plus the
    summary counts the plan asks for. Orphans are listed explicitly
    so they cannot hide inside the matrix.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_pk=None):
        project = self.get_project()
        requirements = list(
            project.requirements.select_related("created_by").prefetch_related("tasks")
        )
        total = len(requirements)
        implemented = sum(1 for r in requirements if r.is_implemented)
        orphans = [r for r in requirements if r.is_orphan]
        rows = [
            {
                "id": r.id,
                "req_id": r.req_id,
                "title": r.title,
                "type": r.type,
                "priority": r.priority,
                "status": r.status,
                "version": r.version,
                "is_implemented": r.is_implemented,
                "is_orphan": r.is_orphan,
                "linked_tasks": [
                    {"id": t.id, "title": t.title, "status": t.status}
                    for t in r.tasks.all()
                ],
            }
            for r in requirements
        ]
        return Response({
            "project": project.id,
            "summary": {
                "total_requirements": total,
                "implemented_requirements": implemented,
                # Pending = everything not yet implemented or verified.
                "pending_requirements": total - implemented,
                "requirements_without_tasks": len(orphans),
                "orphan_req_ids": [r.req_id for r in orphans],
                "completion_percent": round(implemented / total * 100) if total else 0,
            },
            "matrix": rows,
        })
