"""
PDF report tests (Phase 5).

The PDF is generated synchronously and must be real bytes starting
with %PDF. Because the report is built with pageCompression=0, its
text is searchable in the raw bytes — so the test can check the
risk assessment id is actually in the document, which is the
snapshot contract: the PDF reuses the dashboard's assessment.
"""
from django.test import TestCase

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    make_org_team,
)
from apps.tasks.models import Task

from .models import Report


class ReportTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.dev = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.dev, "developer")
        self.client = auth_client(self.manager)

    def test_report_generates_pdf_with_assessment_id(self):
        Task.objects.create(
            project=self.project, title="Do a thing", status="todo",
            assignee=self.dev, reporter=self.manager,
        )
        analyzed = self.client.post(f"/api/v1/projects/{self.project.id}/risk/analyze/")
        assessment_id = analyzed.data["id"]
        response = self.client.post(f"/api/v1/projects/{self.project.id}/reports/", {}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["risk_assessment"], assessment_id)
        report = Report.objects.get(pk=response.data["id"])
        pdf = report.file.read()
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn(f"Risk assessment #{assessment_id}".encode(), pdf)
        downloaded = self.client.get(f"/api/v1/reports/{report.id}/")
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded["Content-Type"], "application/pdf")

    def test_report_list_is_paginated_like_other_lists(self):
        self.client.post(f"/api/v1/projects/{self.project.id}/reports/", {}, format="json")
        listed = self.client.get(f"/api/v1/projects/{self.project.id}/reports/")
        self.assertEqual(listed.status_code, 200)
        self.assertIn("results", listed.data)
        self.assertEqual(listed.data["count"], 1)

    def test_empty_project_report_still_works(self):
        response = self.client.post(f"/api/v1/projects/{self.project.id}/reports/", {}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNone(response.data["risk_assessment"])
        report = Report.objects.get(pk=response.data["id"])
        self.assertTrue(report.file.read().startswith(b"%PDF"))

    def test_developer_cannot_generate_report(self):
        response = auth_client(self.dev).post(
            f"/api/v1/projects/{self.project.id}/reports/", {}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Report.objects.count(), 0)
