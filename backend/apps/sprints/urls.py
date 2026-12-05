from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import SprintPlanView, SprintViewSet

router = DefaultRouter()
router.register(r"projects/(?P<project_pk>[^/.]+)/sprints", SprintViewSet, basename="sprints")

plan_list = SprintPlanView.as_view({"get": "list", "post": "create"})
plan_detail = SprintPlanView.as_view({"get": "retrieve"})
plan_approve = SprintPlanView.as_view({"post": "approve"})
plan_reject = SprintPlanView.as_view({"post": "reject"})
sprint_detail = SprintViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"})
sprint_add_task = SprintViewSet.as_view({"post": "add_task"})
sprint_remove_task = SprintViewSet.as_view({"delete": "remove_task"})
sprint_report = SprintViewSet.as_view({"get": "report"})

urlpatterns = [
    # Flat sprint routes (IMPLEMENTATION_PLAN.md §5.3): /sprints/{id}/
    # for detail, tasks and report. These come FIRST for the same
    # reason as the plan-ai paths — the router would otherwise
    # swallow the extra segment as a sprint id.
    path("sprints/<int:pk>/", sprint_detail, name="sprint-detail"),
    path("sprints/<int:pk>/tasks/", sprint_add_task, name="sprint-add-task"),
    path("sprints/<int:pk>/tasks/<int:task_id>/", sprint_remove_task, name="sprint-remove-task"),
    path("sprints/<int:pk>/report/", sprint_report, name="sprint-report"),
    # AI sprint planning paths come FIRST: the router's sprint-detail
    # route would otherwise match "plan-ai" as a sprint id and answer
    # 405 to the POST. Order matters here.
    # AI sprint planning: POST here returns a DRAFT plan (nothing is
    # created except the draft). Approval lives at /sprint-plans/{id}/
    # and is the only thing that creates the sprint.
    path("projects/<int:project_pk>/sprints/plan-ai/", plan_list, name="sprint-plan-list"),
    path("projects/<int:project_pk>/sprints/plan-ai/<int:pk>/", plan_detail, name="sprint-plan-detail"),
    path("sprint-plans/<int:pk>/approve/", plan_approve, name="sprint-plan-approve"),
    path("sprint-plans/<int:pk>/reject/", plan_reject, name="sprint-plan-reject"),
    path("", include(router.urls)),
]
