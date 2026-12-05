// Phase 5 — PDF reports page.
// A manager generates a report for the project; the server builds
// the PDF synchronously (fast for demo-size projects, documented in
// docs/api.md) and the PDF reuses the same risk assessment the
// dashboard shows. Downloads go through the authenticated API
// client as a blob, because a plain link would not carry the JWT.
"use client";

import { use, useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManageProject } from "@/lib/permissions";
import { projectsApi, reportsApi } from "@/lib/services";
import { formatDate } from "@/lib/utils";
import type { Project, ProjectMember, ReportItem } from "@/lib/types";

export default function ReportsPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);

  const isManager = user ? canManageProject(members, user.id) : false;

  async function load() {
    setError(null);
    try {
      const [p, ms, rs] = await Promise.all([
        projectsApi.get(projectId),
        projectsApi.members(projectId),
        reportsApi.list(projectId),
      ]);
      setProject(p);
      setMembers(ms);
      setReports(rs);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load reports."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  async function onGenerate() {
    setActionError(null);
    setGenerating(true);
    try {
      const report = await reportsApi.generate(projectId);
      setReports((prev) => [report, ...prev]);
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not generate the report."));
    } finally {
      setGenerating(false);
    }
  }

  async function onDownload(report: ReportItem) {
    setActionError(null);
    try {
      const blob = await reportsApi.download(report.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `devsync-report-${report.project}-${report.id}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not download the report."));
    }
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !project ? (
        <LoadingState label="Loading reports…" />
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">Reports — {project.name}</h1>
              <p className="mt-1 text-sm text-zinc-500">
                A PDF report covers overview, tasks, the risk score with its factor breakdown, workload, sprint
                progress, requirement traceability, blockers and recommended actions.
              </p>
            </div>
            {isManager && (
              <Button onClick={() => void onGenerate()} disabled={generating}>
                {generating ? "Generating…" : "Generate report"}
              </Button>
            )}
          </div>
          {actionError && <p className="mt-4 text-sm text-red-600">{actionError}</p>}

          <div className="mt-6 grid gap-4">
            {reports.length === 0 ? (
              <EmptyState
                title="No reports yet"
                description="Generate one to get a PDF snapshot of this project as it stands right now."
              />
            ) : (
              reports.map((report) => (
                <Card key={report.id}>
                  <CardHeader>
                    <CardTitle>Report #{report.id}</CardTitle>
                    <p className="mt-1 text-xs text-zinc-500">
                      Generated {formatDate(report.created_at)}
                      {report.created_by_username ? ` by ${report.created_by_username}` : ""}
                      {report.risk_assessment
                        ? ` · risk assessment #${report.risk_assessment}`
                        : " · no risk assessment yet"}
                    </p>
                  </CardHeader>
                  <CardContent>
                    <Button variant="outline" onClick={() => void onDownload(report)}>
                      Download PDF
                    </Button>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </>
      )}
    </AppShell>
  );
}
