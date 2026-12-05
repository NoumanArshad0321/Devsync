from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import RequirementViewSet, TraceabilityView

router = DefaultRouter()
router.register(
    r"projects/(?P<project_pk>[^/.]+)/requirements",
    RequirementViewSet,
    basename="project-requirements",
)

urlpatterns = [
    path("", include(router.urls)),
    path(
        "projects/<int:project_pk>/traceability/",
        TraceabilityView.as_view(),
        name="project-traceability",
    ),
]
