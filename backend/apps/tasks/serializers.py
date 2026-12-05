from rest_framework import serializers

from .models import Comment, SubTask, Task, TaskDependency, TimeEntry, would_create_cycle


class TaskSerializer(serializers.ModelSerializer):
    assignee_username = serializers.CharField(source="assignee.username", read_only=True, default=None)
    reporter_username = serializers.CharField(source="reporter.username", read_only=True, default=None)
    subtask_count = serializers.SerializerMethodField()
    comment_count = serializers.SerializerMethodField()
    is_overdue = serializers.ReadOnlyField()

    class Meta:
        model = Task
        fields = [
            "id", "project", "title", "description", "status", "priority",
            "assignee", "assignee_username", "reporter", "reporter_username",
            "estimated_hours", "actual_hours", "due_date", "is_overdue",
            "subtask_count", "comment_count",
            "created_at", "updated_at", "completed_at",
        ]
        read_only_fields = ["id", "project", "reporter", "actual_hours", "created_at", "updated_at", "completed_at"]

    def get_subtask_count(self, obj):
        return obj.subtasks.count()

    def get_comment_count(self, obj):
        return obj.comments.count()

    def validate_estimated_hours(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Estimated hours cannot be negative.")
        return value


class TaskStatusSerializer(serializers.Serializer):
    """Kanban moves: only the status may change through this endpoint."""

    status = serializers.ChoiceField(choices=Task.STATUS_CHOICES)


class SubTaskSerializer(serializers.ModelSerializer):
    assignee_username = serializers.CharField(source="assignee.username", read_only=True, default=None)

    class Meta:
        model = SubTask
        fields = ["id", "task", "title", "status", "assignee", "assignee_username", "due_date", "created_at"]
        read_only_fields = ["id", "task", "created_at"]


class TaskDependencySerializer(serializers.ModelSerializer):
    task_title = serializers.CharField(source="task.title", read_only=True)
    depends_on_title = serializers.CharField(source="depends_on_task.title", read_only=True)

    class Meta:
        model = TaskDependency
        fields = ["id", "task", "depends_on_task", "task_title", "depends_on_title", "type", "created_at"]
        read_only_fields = ["id", "task", "created_at"]

    def validate(self, attrs):
        task = self.context["task"]
        depends_on = attrs.get("depends_on_task")
        if depends_on is None:
            return attrs
        if depends_on.project_id != task.project_id:
            raise serializers.ValidationError(
                {"depends_on_task": "A task can only depend on tasks in the same project."}
            )
        if would_create_cycle(task, depends_on):
            raise serializers.ValidationError(
                {"depends_on_task": "This dependency would create a cycle."}
            )
        return attrs


class CommentSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "task", "author", "author_username", "body", "mentions", "created_at", "updated_at"]
        read_only_fields = ["id", "task", "author", "created_at", "updated_at"]


class TimeEntrySerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = TimeEntry
        fields = ["id", "task", "user", "username", "hours", "date", "note", "created_at"]
        read_only_fields = ["id", "task", "user", "created_at"]

    def validate_hours(self, value):
        if value <= 0:
            raise serializers.ValidationError("Hours must be greater than zero.")
        if value > 24:
            raise serializers.ValidationError("A single entry cannot exceed 24 hours.")
        return value
