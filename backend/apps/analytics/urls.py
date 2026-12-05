from django.urls import path

from .views import ContributionView

urlpatterns = [
    path(
        "projects/<int:project_pk>/analytics/contributions/",
        ContributionView.as_view(),
        name="analytics-contributions",
    ),
]
