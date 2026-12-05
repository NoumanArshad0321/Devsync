from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    RiskAnalyzeView,
    RiskConfigurationView,
    RiskHistoryView,
    RiskLatestView,
    WorkloadRecommendationViewSet,
    WorkloadRecommendView,
    WorkloadSummaryView,
)

router = DefaultRouter()
router.register(
    r"workload-recommendations",
    WorkloadRecommendationViewSet,
    basename="workload-recommendations",
)

urlpatterns = [
    path("", include(router.urls)),
    path("projects/<int:project_pk>/risk/analyze/", RiskAnalyzeView.as_view(), name="risk-analyze"),
    path("projects/<int:project_pk>/risk/latest/", RiskLatestView.as_view(), name="risk-latest"),
    path("projects/<int:project_pk>/risk/history/", RiskHistoryView.as_view(), name="risk-history"),
    path(
        "organizations/<int:org_pk>/risk-configuration/",
        RiskConfigurationView.as_view(),
        name="risk-configuration",
    ),
    path("projects/<int:project_pk>/workload/", WorkloadSummaryView.as_view(), name="workload-summary"),
    path(
        "projects/<int:project_pk>/workload/recommend/",
        WorkloadRecommendView.as_view(),
        name="workload-recommend",
    ),
]
