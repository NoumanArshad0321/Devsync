"""Helpers shared by every viewset nested under a project."""
from django.http import Http404

from apps.accounts.permissions import can_view_project

from .models import Project


class ProjectScopedMixin:
    """Resolve ``project_pk`` from the URL and enforce membership.

    Non-members get a 404 (not 403) so the API never confirms that
    a project exists for someone who cannot see it.
    """

    _project = None

    def get_project(self):
        if self._project is not None:
            return self._project
        project_pk = self.kwargs.get("project_pk")
        try:
            project = Project.objects.select_related("organization").get(pk=project_pk)
        except Project.DoesNotExist:
            raise Http404("Project not found.")
        if not can_view_project(self.request.user, project):
            raise Http404("Project not found.")
        self._project = project
        return project
