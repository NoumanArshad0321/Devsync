"""Task endpoints.

Permission summary (enforced here, on the backend):
  * View tasks: project members (+ organisation admins).
  * Create / delete tasks, edit any field, manage dependencies:
    project manager only.
  * Change a task's status: the project manager, or the developer
    the task is assigned to — and nobody else. Developers may change
    ONLY the status, never the title, assignee or estimates.
  * Comments / time entries: any project member; time is logged by
    the assignee (or a manager).
"""
from django.db.models import Q
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import OrganizationMembership
from apps.accounts.permissions import can_manage_project, can_view_project
from apps.common.models import log_activity
from apps.notifications.services import notify
from apps.projects.mixins import ProjectScopedMixin
from apps.projects.models import ProjectMember

from .mixins import TaskScopedMixin
from .models import Comment, SubTask, Task, TaskDependency, TimeEntry
from .serializers import (
    CommentSerializer,
    SubTaskSerializer,
    TaskDependencySerializer,
    TaskSerializer,
    TaskStatusSerializer,
    TimeEntrySerializer,
)


def _visible_project_ids(user):
    """IDs of projects the user may see (member, or org admin)."""
    admin_org_ids = OrganizationMembership.objects.filter(user=user, role="admin").values("organization_id")
    member_ids = ProjectMember.objects.filter(user=user).values("project_id")
    from apps.projects.models import Project

    return Project.objects.filter(
        Q(id__in=member_ids) | Q(organization_id__in=admin_org_ids)
    ).values("id")


class TaskViewSet(ProjectScopedMixin, viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "priority", "assignee"]
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "due_date", "priority"]

    def get_queryset(self):
        if "project_pk" in self.kwargs:
            return self.get_project().tasks.select_related("assignee", "reporter")
        return Task.objects.filter(project_id__in=_visible_project_ids(self.request.user)).select_related(
            "assignee", "reporter"
        )

    def perform_create(self, serializer):
        project = self.get_project()
        if not can_manage_project(self.request.user, project):
            raise PermissionDenied("Only a project manager can create tasks.")
        assignee = serializer.validated_data.get("assignee")
        if assignee and not ProjectMember.objects.filter(project=project, user=assignee).exists():
            raise ValidationError({"assignee": "The assignee must be a member of this project."})
        task = serializer.save(project=project, reporter=self.request.user)
        log_activity(self.request.user, "task.created", task, project=project,
                     details={"title": task.title})
        # Notify the assignee (but not when the manager assigns a task
        # to themselves — that would be noise).
        if assignee and assignee.id != self.request.user.id:
            notify(
                assignee, "task_assigned",
                f"Task assigned: {task.title}",
                f"{self.request.user.username} assigned '{task.title}' to you in {project.name}.",
                link=f"/projects/{project.id}/tasks/{task.id}",
            )

    def create(self, request, *args, **kwargs):
        if "project_pk" not in self.kwargs:
            raise ValidationError("Create a task under its project: POST /projects/{id}/tasks/.")
        return super().create(request, *args, **kwargs)

    def perform_update(self, serializer):
        task = self.get_object()
        user = self.request.user
        if can_manage_project(user, task.project):
            old_assignee_id = task.assignee_id
            serializer.save()
            log_activity(user, "task.updated", task, project=task.project)
            # A changed assignee is a new assignment: tell the new person.
            new_assignee = serializer.validated_data.get("assignee")
            new_assignee_id = new_assignee.id if new_assignee is not None else None
            if new_assignee_id is not None and new_assignee_id != old_assignee_id:
                if new_assignee_id != user.id:
                    notify(
                        new_assignee, "task_assigned",
                        f"Task assigned: {task.title}",
                        f"{user.username} assigned '{task.title}' to you in {task.project.name}.",
                        link=f"/projects/{task.project_id}/tasks/{task.id}",
                    )
            return
        # A developer may only change the status of their own task.
        changed = set(serializer.validated_data.keys())
        if task.assignee_id == user.id and changed <= {"status"}:
            old_status = task.status
            serializer.save()
            log_activity(user, "task.status_changed", task, project=task.project,
                         details={"from": old_status, "to": serializer.validated_data.get("status")})
            return
        raise PermissionDenied("Only a project manager can edit this task. "
                               "Developers may only change the status of tasks assigned to them.")

    def perform_destroy(self, instance):
        if not can_manage_project(self.request.user, instance.project):
            raise PermissionDenied("Only a project manager can delete tasks.")
        log_activity(self.request.user, "task.deleted", instance, project=None,
                     details={"title": instance.title})
        instance.delete()

    @action(detail=True, methods=["patch"], url_path="status")
    def change_status(self, request, pk=None, project_pk=None):
        """Kanban move: PATCH /tasks/{id}/status/ {"status": "in_progress"}"""
        task = self.get_object()
        user = request.user
        if not (can_manage_project(user, task.project) or task.assignee_id == user.id):
            raise PermissionDenied("Only the assignee or a project manager can change a task's status.")
        serializer = TaskStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        old_status = task.status
        task.status = serializer.validated_data["status"]
        task.save()
        log_activity(user, "task.status_changed", task, project=task.project,
                     details={"from": old_status, "to": task.status})
        return Response(TaskSerializer(task).data)


class SubTaskViewSet(TaskScopedMixin, viewsets.ModelViewSet):
    serializer_class = SubTaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.get_task().subtasks.select_related("assignee")

    def perform_create(self, serializer):
        task = self.get_task()
        user = self.request.user
        if not (can_manage_project(user, task.project) or task.assignee_id == user.id):
            raise PermissionDenied("Only the assignee or a project manager can add subtasks.")
        serializer.save(task=task)

    def perform_update(self, serializer):
        task = self.get_task()
        subtask = self.get_object()
        user = self.request.user
        if not (can_manage_project(user, task.project) or subtask.assignee_id == user.id):
            raise PermissionDenied("Only the subtask assignee or a project manager can edit it.")
        serializer.save()

    def perform_destroy(self, instance):
        task = self.get_task()
        if not can_manage_project(self.request.user, task.project):
            raise PermissionDenied("Only a project manager can delete subtasks.")
        instance.delete()


class TaskDependencyViewSet(TaskScopedMixin, viewsets.ModelViewSet):
    serializer_class = TaskDependencySerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "delete"]

    def get_queryset(self):
        return self.get_task().dependencies.select_related("depends_on_task")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["task"] = self.get_task()
        return context

    def perform_create(self, serializer):
        task = self.get_task()
        if not can_manage_project(self.request.user, task.project):
            raise PermissionDenied("Only a project manager can add dependencies.")
        serializer.save(task=task)

    def perform_destroy(self, instance):
        task = self.get_task()
        if not can_manage_project(self.request.user, task.project):
            raise PermissionDenied("Only a project manager can remove dependencies.")
        instance.delete()


class CommentViewSet(TaskScopedMixin, viewsets.ModelViewSet):
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        return self.get_task().comments.select_related("author").prefetch_related("mentions")

    def perform_create(self, serializer):
        task = self.get_task()
        comment = serializer.save(task=task, author=self.request.user)
        log_activity(self.request.user, "task.comment_added", task, project=task.project)
        # @mentions notify the mentioned users (not the author).
        for mentioned in comment.mentions.all():
            if mentioned.id != self.request.user.id:
                notify(
                    mentioned, "comment_mention",
                    f"{self.request.user.username} mentioned you on '{task.title}'",
                    comment.body[:200],
                    link=f"/projects/{task.project_id}/tasks/{task.id}",
                )

    def perform_update(self, serializer):
        comment = self.get_object()
        task = self.get_task()
        if comment.author_id != self.request.user.id and not can_manage_project(self.request.user, task.project):
            raise PermissionDenied("Only the author or a project manager can edit a comment.")
        serializer.save()

    def perform_destroy(self, instance):
        task = self.get_task()
        if instance.author_id != self.request.user.id and not can_manage_project(self.request.user, task.project):
            raise PermissionDenied("Only the author or a project manager can delete a comment.")
        instance.delete()


class TimeEntryViewSet(TaskScopedMixin, viewsets.ModelViewSet):
    serializer_class = TimeEntrySerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        return self.get_task().time_entries.select_related("user")

    def perform_create(self, serializer):
        task = self.get_task()
        user = self.request.user
        if not (can_manage_project(user, task.project) or task.assignee_id == user.id):
            raise PermissionDenied("Only the assignee or a project manager can log time on a task.")
        serializer.save(task=task, user=user)

    def perform_update(self, serializer):
        entry = self.get_object()
        task = self.get_task()
        if entry.user_id != self.request.user.id and not can_manage_project(self.request.user, task.project):
            raise PermissionDenied("Only the person who logged the time or a manager can edit it.")
        serializer.save()

    def perform_destroy(self, instance):
        task = self.get_task()
        if instance.user_id != self.request.user.id and not can_manage_project(self.request.user, task.project):
            raise PermissionDenied("Only the person who logged the time or a manager can delete it.")
        instance.delete()
