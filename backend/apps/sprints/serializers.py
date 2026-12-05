"""Sprint serializers (Phase 5)."""
from rest_framework import serializers

from .models import Sprint, SprintPlan, SprintTask


class SprintTaskSerializer(serializers.ModelSerializer):
    task_title = serializers.CharField(source="task.title", read_only=True)
    task_status = serializers.CharField(source="task.status", read_only=True)
    assignee_username = serializers.CharField(
        source="task.assignee.username", read_only=True, default=None
    )

    class Meta:
        model = SprintTask
        fields = ["id", "sprint", "task", "task_title", "task_status", "assignee_username", "added_at"]
        read_only_fields = ["id", "sprint", "added_at"]


class SprintSerializer(serializers.ModelSerializer):
    task_count = serializers.ReadOnlyField()
    completed_task_count = serializers.ReadOnlyField()
    progress_percent = serializers.ReadOnlyField()
    tasks = SprintTaskSerializer(source="sprint_tasks", many=True, read_only=True)

    class Meta:
        model = Sprint
        fields = [
            "id", "project", "name", "goal", "start_date", "end_date", "status",
            "task_count", "completed_task_count", "progress_percent", "tasks",
            "created_by", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "project", "created_by", "created_at", "updated_at"]


class SprintPlanSerializer(serializers.ModelSerializer):
    source_label = serializers.SerializerMethodField()

    class Meta:
        model = SprintPlan
        fields = [
            "id", "project", "goals", "duration_days", "source", "source_label",
            "status", "plan_json", "sprint", "created_by", "decided_by",
            "decided_at", "created_at",
        ]
        read_only_fields = [
            "id", "project", "source", "source_label", "status", "plan_json",
            "sprint", "created_by", "decided_by", "decided_at", "created_at",
        ]

    def get_source_label(self, obj):
        return "AI-assisted (Gemini)" if obj.source == "ai" else "Rule-based fallback"
