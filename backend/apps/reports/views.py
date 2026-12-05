"""
Report endpoints (Phase 5).

Generation is SYNCHRONOUS (see apps/reports/models.py for why):
POST creates the report and returns it ready to download in the
same response. Only project managers may generate a report; any
project member may download one.
"""
from django.core.files.base import ContentFile
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import can_manage_project, can_view_project
from apps.common.models import log_activity
from apps.projects.mixins import ProjectScopedMixin

from .models import Report
from .pdf import build_report_pdf
from .serializers import ReportSerializer


class ReportListCreateView(ProjectScopedMixin, generics.ListCreateAPIView):
    """GET is the standard paginated list (like every other list
    endpoint); POST generates the PDF synchronously and returns the
    report ready to download in the same response."""

    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.get_project().reports.select_related("risk_assessment").order_by("-created_at")

    def create(self, request, *args, **kwargs):
        project = self.get_project()
        if not can_manage_project(request.user, project):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Only a project manager can generate a report.")
        pdf_bytes, assessment = build_report_pdf(project)
        filename = f"devsync-report-{project.slug}-{timezone.now():%Y%m%d-%H%M%S}.pdf"
        report = Report(project=project, risk_assessment=assessment, created_by=request.user)
        report.file.save(filename, ContentFile(pdf_bytes), save=True)
        log_activity(request.user, "report.generated", report, project=project,
                     details={"assessment_id": assessment.id if assessment else None})
        return Response(ReportSerializer(report).data, status=status.HTTP_201_CREATED)


class ReportDownloadView(APIView):
    """GET /reports/{id}/ — streams the PDF. Members only."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk=None):
        try:
            report = Report.objects.select_related("project").get(pk=pk)
        except Report.DoesNotExist:
            raise Http404("Report not found.")
        if not can_view_project(request.user, report.project):
            raise Http404("Report not found.")
        response = FileResponse(report.file.open("rb"), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{report.file.name.split("/")[-1]}"'
        return response
