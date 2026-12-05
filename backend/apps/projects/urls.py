from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import MilestoneViewSet, ProjectMemberViewSet, ProjectViewSet

router = DefaultRouter()
router.register(r"projects", ProjectViewSet, basename="project")
router.register(
    r"projects/(?P<project_pk>[^/.]+)/members", ProjectMemberViewSet, basename="project-members"
)
router.register(
    r"projects/(?P<project_pk>[^/.]+)/milestones", MilestoneViewSet, basename="project-milestones"
)

urlpatterns = [path("", include(router.urls))]
