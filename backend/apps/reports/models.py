"""
PDF reports (Phase 5).

A Report is a SNAPSHOT of one project at one moment: it stores the
RiskAssessment it was generated from, so the numbers in the PDF can
never disagree with the dashboard that showed them.

Generation is SYNCHRONOUS in the request (documented choice):
ReportLab builds these reports in well under a second for demo-size
projects, and there is no Celery worker in this codebase yet — a
background job would need infrastructure the project does not have.
If a project ever grows large enough for generation to feel slow,
the honest next step is a Celery task + a status endpoint (Phase 6),
not a fake "processing" screen. Charts are drawn with ReportLab's
own graphics (no matplotlib dependency).

The PDF is built with pageCompression=0 on purpose: the report's
tests check the PDF bytes contain the risk assessment id, and
compressed page streams would hide that text.
"""
from django.conf import settings
from django.db import models


class Report(models.Model):
    STATUS_READY = "ready"
    STATUS_CHOICES = [(STATUS_READY, "Ready")]

    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="reports"
    )
    # The assessment this report is a snapshot of (may be None when
    # no risk analysis has been run yet — the PDF says so).
    risk_assessment = models.ForeignKey(
        "intelligence.RiskAssessment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_READY)
    file = models.FileField(upload_to="reports/")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reports_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):  # pragma: no cover - admin display
        return f"Report for {self.project.name} ({self.created_at:%Y-%m-%d})"
