from rest_framework import serializers

from .models import ActivityLog


class ActivityLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor.username", read_only=True, default=None)

    class Meta:
        model = ActivityLog
        fields = [
            "id", "actor", "actor_username", "action",
            "object_type", "object_id", "project", "details", "created_at",
        ]
        read_only_fields = fields
