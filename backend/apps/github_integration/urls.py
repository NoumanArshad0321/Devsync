from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import GitHubActivityView, GitHubRepositoryViewSet, TaskGitHubLinkViewSet, github_webhook

router = DefaultRouter()
router.register(
    r"projects/(?P<project_pk>[^/.]+)/github/repos",
    GitHubRepositoryViewSet,
    basename="github-repos",
)
router.register(
    r"tasks/(?P<task_pk>[^/.]+)/github-links",
    TaskGitHubLinkViewSet,
    basename="task-github-links",
)

activity_list = GitHubActivityView.as_view({"get": "list"})
repo_connect = GitHubRepositoryViewSet.as_view({"post": "create"})

urlpatterns = [
    path("", include(router.urls)),
    # The plan's connect endpoint is an alias for creating a repo
    # through the viewset (same validation, same one-time secret).
    path("projects/<int:project_pk>/github/connect/", repo_connect, name="github-connect"),
    path("projects/<int:project_pk>/github/activity/", activity_list, name="github-activity"),
    path("webhooks/github/", github_webhook, name="github-webhook"),
]
