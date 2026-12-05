"""DevSync 2.0 API URLs — all API routes live under /api/v1/."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.projects.urls")),
    path("api/v1/", include("apps.tasks.urls")),
    path("api/v1/", include("apps.requirements.urls")),
    path("api/v1/", include("apps.intelligence.urls")),
    path("api/v1/", include("apps.sprints.urls")),
    path("api/v1/", include("apps.github_integration.urls")),
    path("api/v1/", include("apps.analytics.urls")),
    path("api/v1/", include("apps.reports.urls")),
    path("api/v1/", include("apps.notifications.urls")),
    path("api/v1/", include("apps.common.urls")),
]
