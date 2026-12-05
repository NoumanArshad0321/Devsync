"""GitHub serializers (Phase 5).

Note what is NOT here: `token_encrypted` and `webhook_secret`
never appear in any serializer. The token can never leak through
an API response, and the webhook secret is returned exactly once,
in the connect response body (see views.py), not through a model
serializer.
"""
from rest_framework import serializers

from .models import GitHubEvent, GitHubRepository, TaskGitHubLink


class GitHubRepositorySerializer(serializers.ModelSerializer):
    class Meta:
        model = GitHubRepository
        fields = [
            "id", "project", "repo_full_name", "repo_url", "default_branch",
            "connected_by", "created_at",
        ]
        read_only_fields = ["id", "project", "repo_url", "default_branch", "connected_by", "created_at"]


class GitHubEventSerializer(serializers.ModelSerializer):
    repo_full_name = serializers.CharField(source="repository.repo_full_name", read_only=True)
    linked_task_title = serializers.CharField(
        source="linked_task.title", read_only=True, default=None
    )

    class Meta:
        model = GitHubEvent
        fields = [
            "id", "repository", "repo_full_name", "event_type", "external_id",
            "title", "url", "actor_login", "linked_task", "linked_task_title",
            "occurred_at", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class TaskGitHubLinkSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskGitHubLink
        fields = ["id", "task", "kind", "number", "url", "title", "state", "created_at"]
        read_only_fields = ["id", "task", "title", "state", "created_at"]
