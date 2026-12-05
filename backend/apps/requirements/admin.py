from django.contrib import admin

from .models import Requirement, TaskRequirement


@admin.register(Requirement)
class RequirementAdmin(admin.ModelAdmin):
    list_display = ("req_id", "title", "project", "type", "priority", "status", "version")
    list_filter = ("type", "priority", "status", "project")
    search_fields = ("req_id", "title")


@admin.register(TaskRequirement)
class TaskRequirementAdmin(admin.ModelAdmin):
    list_display = ("requirement", "task")
