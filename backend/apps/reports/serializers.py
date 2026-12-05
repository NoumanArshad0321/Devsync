"""Report serializers (Phase 5)."""
from rest_framework import serializers

from .models import Report


class ReportSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = [
            "id", "project", "risk_assessment", "status", "download_url", "created_at",
        ]
        read_only_fields = ["id", "project", "risk_assessment", "status", "download_url", "created_at"]

    def get_download_url(self, obj):
        return f"/api/v1/reports/{obj.id}/"
