from django.contrib import admin

from .models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("action", "object_type", "object_id", "actor", "project", "created_at")
    list_filter = ("action", "object_type")
    search_fields = ("action", "object_type")
    readonly_fields = ("actor", "action", "object_type", "object_id", "project", "details", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
