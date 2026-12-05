from django.contrib import admin

from .models import RiskAssessment, RiskConfiguration, RiskFactor, WorkloadRecommendation


@admin.register(RiskConfiguration)
class RiskConfigurationAdmin(admin.ModelAdmin):
    list_display = ("organization", "weight_overdue", "weight_blocked", "weight_workload")


@admin.register(RiskAssessment)
class RiskAssessmentAdmin(admin.ModelAdmin):
    list_display = ("project", "score", "category", "created_at")
    list_filter = ("category", "project")


@admin.register(RiskFactor)
class RiskFactorAdmin(admin.ModelAdmin):
    list_display = ("assessment", "factor_name", "contribution_points")


@admin.register(WorkloadRecommendation)
class WorkloadRecommendationAdmin(admin.ModelAdmin):
    list_display = ("project", "task", "recommended_user", "status")
    list_filter = ("status", "project")
