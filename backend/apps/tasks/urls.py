from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CommentViewSet,
    SubTaskViewSet,
    TaskDependencyViewSet,
    TaskViewSet,
    TimeEntryViewSet,
)

router = DefaultRouter()
# Nested under a project for list/create; flat for detail (see views).
router.register(r"projects/(?P<project_pk>[^/.]+)/tasks", TaskViewSet, basename="project-tasks")
router.register(r"tasks", TaskViewSet, basename="tasks")
router.register(r"tasks/(?P<task_pk>[^/.]+)/subtasks", SubTaskViewSet, basename="task-subtasks")
router.register(
    r"tasks/(?P<task_pk>[^/.]+)/dependencies", TaskDependencyViewSet, basename="task-dependencies"
)
router.register(r"tasks/(?P<task_pk>[^/.]+)/comments", CommentViewSet, basename="task-comments")
router.register(r"tasks/(?P<task_pk>[^/.]+)/time", TimeEntryViewSet, basename="task-time")

urlpatterns = [path("", include(router.urls))]
