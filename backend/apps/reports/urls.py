from django.urls import path

from .views import ReportDownloadView, ReportListCreateView

urlpatterns = [
    path(
        "projects/<int:project_pk>/reports/",
        ReportListCreateView.as_view(),
        name="reports-list-create",
    ),
    path("reports/<int:pk>/", ReportDownloadView.as_view(), name="report-download"),
]
