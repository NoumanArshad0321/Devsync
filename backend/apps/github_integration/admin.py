from django.contrib import admin

from .models import GitHubEvent, GitHubRepository, TaskGitHubLink


@admin.register(GitHubRepository)
class GitHubRepositoryAdmin(admin.ModelAdmin):
    # The encrypted token is deliberately NOT shown in the admin:
    # it is a secret, and the admin is not a place for secrets.
    list_display = ("repo_full_name", "project", "default_branch", "created_at")
    search_fields = ("repo_full_name",)


@admin.register(GitHubEvent)
class GitHubEventAdmin(admin.ModelAdmin):
    list_display = ("event_type", "title", "repository", "occurred_at")
    list_filter = ("event_type",)


@admin.register(TaskGitHubLink)
class TaskGitHubLinkAdmin(admin.ModelAdmin):
    list_display = ("task", "kind", "number", "state")
    list_filter = ("kind", "state")
