from django.contrib import admin

from .models import Sprint, SprintPlan, SprintTask


@admin.register(Sprint)
class SprintAdmin(admin.ModelAdmin):
    list_display = ("name", "project", "status", "start_date", "end_date")
    list_filter = ("status", "project")


@admin.register(SprintTask)
class SprintTaskAdmin(admin.ModelAdmin):
    list_display = ("sprint", "task")


@admin.register(SprintPlan)
class SprintPlanAdmin(admin.ModelAdmin):
    list_display = ("project", "source", "status", "duration_days", "created_at")
    list_filter = ("source", "status")
