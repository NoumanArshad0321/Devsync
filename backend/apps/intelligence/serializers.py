"""
Intelligence serializers (Phase 4).
"""
from rest_framework import serializers

from .models import RiskAssessment, RiskConfiguration, RiskFactor, WorkloadRecommendation


class RiskFactorSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiskFactor
        fields = [
            "id", "factor_key", "factor_name", "value", "ratio",
            "contribution_points", "explanation",
        ]


class RiskAssessmentSerializer(serializers.ModelSerializer):
    factors = RiskFactorSerializer(many=True, read_only=True)
    problems = serializers.ReadOnlyField()
    recommended_actions = serializers.ReadOnlyField()
    computed_by_username = serializers.CharField(
        source="computed_by.username", read_only=True, default=None
    )

    class Meta:
        model = RiskAssessment
        fields = [
            "id", "project", "score", "category", "computed_by",
            "computed_by_username", "factors", "problems",
            "recommended_actions", "snapshot_json", "created_at",
        ]
        read_only_fields = ["id", "project", "score", "category", "created_at"]


class RiskConfigurationSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiskConfiguration
        fields = [
            "id", "organization", "weight_overdue", "weight_blocked",
            "weight_workload", "weight_sprint", "weight_dependency",
            "low_max", "medium_max", "updated_at",
        ]
        read_only_fields = ["id", "organization", "updated_at"]

    def validate(self, attrs):
        # Weights must add to 100 — the model also checks this, but
        # validating here gives the API a clean field-level error.
        weights = [
            attrs.get("weight_overdue", getattr(self.instance, "weight_overdue", 30)),
            attrs.get("weight_blocked", getattr(self.instance, "weight_blocked", 25)),
            attrs.get("weight_workload", getattr(self.instance, "weight_workload", 20)),
            attrs.get("weight_sprint", getattr(self.instance, "weight_sprint", 15)),
            attrs.get("weight_dependency", getattr(self.instance, "weight_dependency", 10)),
        ]
        if sum(weights) != 100:
            raise serializers.ValidationError(
                {"weights": f"Risk weights must add up to 100, not {sum(weights)}."}
            )
        return attrs


class WorkloadRecommendationSerializer(serializers.ModelSerializer):
    recommended_username = serializers.CharField(
        source="recommended_user.username", read_only=True
    )
    task_title = serializers.CharField(source="task.title", read_only=True, default=None)
    requested_by_username = serializers.CharField(
        source="requested_by.username", read_only=True, default=None
    )
    decided_by_username = serializers.CharField(
        source="decided_by.username", read_only=True, default=None
    )

    class Meta:
        model = WorkloadRecommendation
        fields = [
            "id", "project", "task", "task_title", "recommended_user",
            "recommended_username", "status", "reason_json", "requested_by",
            "requested_by_username", "decided_by", "decided_by_username",
            "decided_at", "created_at",
        ]
        read_only_fields = [
            "id", "project", "task", "recommended_user", "status",
            "requested_by", "decided_by", "decided_at", "created_at",
        ]
