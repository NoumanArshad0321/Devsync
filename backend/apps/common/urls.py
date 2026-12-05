from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ActivityLogViewSet, health_check

router = DefaultRouter()
router.register(r"activity", ActivityLogViewSet, basename="activity")

urlpatterns = [
    # Phase 6 — public health check for Render (healthCheckPath in
    # backend/render.yaml). It answers 200 without authentication and
    # reveals nothing about the system except that it is up.
    path("health/", health_check, name="health"),
    path("", include(router.urls)),
]
