"""
Requirement serializers (Phase 4).

The list/detail serializer shows the linked tasks inline, so the
frontend can render the traceability matrix without a second call
per requirement.
"""
from rest_framework import serializers

from apps.tasks.models import Task

from .models import Requirement, TaskRequirement


class LinkedTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ["id", "title", "status", "priority"]


class RequirementSerializer(serializers.ModelSerializer):
    linked_tasks = LinkedTaskSerializer(source="tasks", many=True, read_only=True)
    task_count = serializers.SerializerMethodField()
    is_orphan = serializers.ReadOnlyField()
    is_implemented = serializers.ReadOnlyField()
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=None
    )

    class Meta:
        model = Requirement
        fields = [
            "id", "project", "req_id", "title", "description", "type",
            "priority", "status", "source", "created_by", "created_by_username",
            "version", "linked_tasks", "task_count", "is_orphan", "is_implemented",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "project", "req_id", "created_by", "version",
            "created_at", "updated_at",
        ]

    def get_task_count(self, obj):
        return obj.tasks.count()


class TaskRequirementSerializer(serializers.ModelSerializer):
    task_title = serializers.CharField(source="task.title", read_only=True)
    task_status = serializers.CharField(source="task.status", read_only=True)

    class Meta:
        model = TaskRequirement
        fields = ["id", "requirement", "task", "task_title", "task_status", "created_at"]
        read_only_fields = ["id", "requirement", "created_at"]
