"""Resolve ``task_pk`` from the URL and enforce project membership."""
from django.http import Http404

from apps.accounts.permissions import can_view_project

from .models import Task


class TaskScopedMixin:
    _task = None

    def get_task(self):
        if self._task is not None:
            return self._task
        task_pk = self.kwargs.get("task_pk")
        try:
            task = Task.objects.select_related("project__organization").get(pk=task_pk)
        except Task.DoesNotExist:
            raise Http404("Task not found.")
        if not can_view_project(self.request.user, task.project):
            raise Http404("Task not found.")
        self._task = task
        return task
