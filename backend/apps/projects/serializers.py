from rest_framework import serializers

from .models import Milestone, Project, ProjectMember


class ProjectSerializer(serializers.ModelSerializer):
    progress_percent = serializers.ReadOnlyField()
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id", "organization", "name", "slug", "description", "status",
            "start_date", "end_date", "created_by", "progress_percent",
            "member_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "created_by", "created_at", "updated_at"]

    def get_member_count(self, obj):
        return obj.members.count()


class ProjectMemberSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = ProjectMember
        fields = ["id", "project", "user", "username", "email", "role", "joined_at"]
        read_only_fields = ["id", "project", "joined_at"]


class MilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Milestone
        fields = ["id", "project", "title", "description", "due_date", "status", "created_at"]
        read_only_fields = ["id", "project", "created_at"]
