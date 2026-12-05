"""Project, project-member and milestone endpoints.

Permission summary (enforced here, on the backend):
  * List / view a project: project members + organisation admins.
  * Create a project: organisation admin or manager only.
  * Edit / delete a project, manage members & milestones:
    project manager (or organisation admin) only.
"""
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts.models import Organization, OrganizationMembership
from apps.accounts.permissions import can_create_project, can_manage_project, get_org_role
from apps.common.models import log_activity

from .mixins import ProjectScopedMixin
from .models import Milestone, Project, ProjectMember
from .serializers import MilestoneSerializer, ProjectMemberSerializer, ProjectSerializer


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "organization"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at", "status"]

    def get_queryset(self):
        user = self.request.user
        # Projects the user is a member of, or in organisations they admin.
        admin_org_ids = OrganizationMembership.objects.filter(
            user=user, role="admin"
        ).values("organization_id")
        return (
            Project.objects.filter(
                Q(members__user=user) | Q(organization_id__in=admin_org_ids)
            )
            .distinct()
            .select_related("organization", "created_by")
        )

    def perform_create(self, serializer):
        org_id = self.request.data.get("organization")
        try:
            org = Organization.objects.get(pk=org_id)
        except (Organization.DoesNotExist, TypeError, ValueError):
            from django.http import Http404

            raise Http404("Organization not found.")
        if not can_create_project(self.request.user, org):
            raise PermissionDenied("Only an organisation admin or manager can create a project.")
        project = serializer.save(organization=org, created_by=self.request.user)
        # The creator becomes the project manager.
        ProjectMember.objects.create(project=project, user=self.request.user, role="manager")
        log_activity(self.request.user, "project.created", project, project=project,
                     details={"name": project.name})

    def _check_manager(self):
        if not can_manage_project(self.request.user, self.get_object()):
            raise PermissionDenied("Only a project manager can do this.")

    def perform_update(self, serializer):
        self._check_manager()
        project = serializer.save()
        log_activity(self.request.user, "project.updated", project, project=project)

    def perform_destroy(self, instance):
        self._check_manager()
        log_activity(self.request.user, "project.deleted", instance, project=None,
                     details={"name": instance.name})
        instance.delete()

    @action(detail=True, methods=["get"])
    def progress(self, request, pk=None):
        """Project progress summary: counts + completion percentage.

        Phase 6 — one aggregate query, not one COUNT per number.
        The old version ran 6 queries (4 counts here + 2 more inside
        progress_percent); this runs 1 no matter how many tasks the
        project has. See apps/intelligence/tests_performance.py.
        """
        from django.db.models import Count, Q

        project = self.get_object()
        counts = project.tasks.aggregate(
            total=Count("id"),
            completed=Count("id", filter=Q(status="completed")),
            overdue=Count(
                "id",
                filter=Q(due_date__lt=timezone.now().date()) & ~Q(status="completed"),
            ),
            blocked=Count("id", filter=Q(status="blocked")),
        )
        total = counts["total"]
        completed = counts["completed"]
        return Response({
            "project": project.id,
            "total_tasks": total,
            "completed_tasks": completed,
            "pending_tasks": total - completed,
            "overdue_tasks": counts["overdue"],
            "blocked_tasks": counts["blocked"],
            "progress_percent": round(completed / total * 100) if total else 0,
        })


class ProjectMemberViewSet(ProjectScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProjectMemberSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        project = self.get_project()
        return project.members.select_related("user")

    def perform_create(self, serializer):
        project = self.get_project()
        if not can_manage_project(self.request.user, project):
            raise PermissionDenied("Only a project manager can add members.")
        user = serializer.validated_data["user"]
        # The new member must already belong to the organisation.
        if not OrganizationMembership.objects.filter(organization=project.organization, user=user).exists():
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"user": "That user is not a member of this project's organisation."})
        member = serializer.save(project=project)
        log_activity(self.request.user, "project.member_added", project, project=project,
                     details={"added": user.username, "role": member.role})

    def perform_update(self, serializer):
        project = self.get_project()
        if not can_manage_project(self.request.user, project):
            raise PermissionDenied("Only a project manager can change member roles.")
        serializer.save()

    def perform_destroy(self, instance):
        project = self.get_project()
        if not can_manage_project(self.request.user, project):
            raise PermissionDenied("Only a project manager can remove members.")
        log_activity(self.request.user, "project.member_removed", project, project=project,
                     details={"removed": instance.user.username})
        instance.delete()


class MilestoneViewSet(ProjectScopedMixin, viewsets.ModelViewSet):
    serializer_class = MilestoneSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status"]
    ordering_fields = ["due_date", "created_at"]

    def get_queryset(self):
        return self.get_project().milestones.all()

    def perform_create(self, serializer):
        project = self.get_project()
        if not can_manage_project(self.request.user, project):
            raise PermissionDenied("Only a project manager can create milestones.")
        milestone = serializer.save(project=project)
        log_activity(self.request.user, "milestone.created", milestone, project=project,
                     details={"title": milestone.title})

    def _check_manager(self):
        if not can_manage_project(self.request.user, self.get_project()):
            raise PermissionDenied("Only a project manager can do this.")

    def perform_update(self, serializer):
        self._check_manager()
        serializer.save()

    def perform_destroy(self, instance):
        self._check_manager()
        instance.delete()
