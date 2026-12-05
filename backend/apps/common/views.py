"""Read-only activity feed. A user only sees activity for projects
they belong to (or, for organisation admins, their organisations)."""
from django.db.models import Q
from rest_framework import permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import get_org_role, get_project_role

from .models import ActivityLog
from .serializers import ActivityLogSerializer


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health_check(request):
    """Phase 6 — public health check for Render (see backend/render.yaml).

    Answers {"status": "ok"} with no authentication and no database
    query, so Render can tell the service is up without logging in.
    It reveals nothing about the system.
    """
    return Response({"status": "ok"})


class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ActivityLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["action", "object_type", "project"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        user = self.request.user
        # Projects the user is a member of, plus projects in organisations
        # where the user is an admin.
        from apps.projects.models import Project, ProjectMember

        member_project_ids = ProjectMember.objects.filter(user=user).values("project_id")
        admin_org_ids = [
            m.organization_id
            for m in user.organization_memberships.all()
            if m.role == "admin"
        ]
        qs = ActivityLog.objects.filter(
            Q(project_id__in=member_project_ids)
            | Q(project__organization_id__in=admin_org_ids)
            | Q(project__isnull=True, actor=user)
        ).select_related("actor", "project")
        project_id = self.request.query_params.get("project")
        if project_id:
            # Extra check: the requested project must be visible to the user.
            try:
                project = Project.objects.get(pk=project_id)
            except Project.DoesNotExist:
                return ActivityLog.objects.none()
            if not get_project_role(user, project) and get_org_role(user, project.organization) != "admin":
                return ActivityLog.objects.none()
        return qs
