// Phase 5 — contribution analytics page.
// Shows contribution INDICATORS per developer: tasks completed,
// pending and delayed, linked PRs and issues, estimated vs actual
// hours, sprint participation. Filters by developer and date range.
// There is deliberately no single productivity score anywhere on
// this page — the backend returns none, and the note it returns is
// shown verbatim.
"use client";

import { use, useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { Card, CardContent, CardHeader, CardTitle, ErrorState, LoadingState } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/form";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { analyticsApi, projectsApi } from "@/lib/services";
import type { ContributionResponse, Project, ProjectMember } from "@/lib/types";

export default function AnalyticsPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [data, setData] = useState<ContributionResponse | null>(null);
  const [developer, setDeveloper] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function load(dev: string, fromDate: string, toDate: string) {
    setError(null);
    try {
      const [p, ms, contrib] = await Promise.all([
        projectsApi.get(projectId),
        projectsApi.members(projectId),
        analyticsApi.contributions(projectId, {
          developer: dev ? Number(dev) : undefined,
          from: fromDate || undefined,
          to: toDate || undefined,
        }),
      ]);
      setProject(p);
      setMembers(ms);
      setData(contrib);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load analytics."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load(developer, from, to);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId, developer, from, to]);

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load(developer, from, to)} />
      ) : !project || !data ? (
        <LoadingState label="Loading analytics…" />
      ) : (
        <>
          <h1 className="text-2xl font-bold">Contribution analytics — {project.name}</h1>
          <p className="mt-1 text-sm text-zinc-500">{data.note}</p>

          <Card className="mt-6">
            <CardHeader>
              <CardTitle>Filters</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-3">
              <div>
                <Label htmlFor="developer">Developer</Label>
                <Select id="developer" value={developer} onChange={(e) => setDeveloper(e.target.value)}>
                  <option value="">All developers</option>
                  {members.map((m) => (
                    <option key={m.user} value={m.user}>
                      {m.username}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <Label htmlFor="from">From</Label>
                <Input id="from" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
              </div>
              <div>
                <Label htmlFor="to">To</Label>
                <Input id="to" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
              </div>
            </CardContent>
          </Card>

          {data.results.length === 0 ? (
            <p className="mt-6 text-sm text-zinc-500">No contributions in this range.</p>
          ) : (
            <div className="mt-6 overflow-x-auto">
              <table className="w-full border-collapse text-sm">
                <thead>
                  <tr className="border-b border-zinc-200 text-left text-zinc-500">
                    <th className="py-2 pr-3">Developer</th>
                    <th className="py-2 pr-3">Completed</th>
                    <th className="py-2 pr-3">Pending</th>
                    <th className="py-2 pr-3">Delayed</th>
                    <th className="py-2 pr-3">PRs linked</th>
                    <th className="py-2 pr-3">PRs merged</th>
                    <th className="py-2 pr-3">Issues closed</th>
                    <th className="py-2 pr-3">Est. hours</th>
                    <th className="py-2 pr-3">Actual hours</th>
                    <th className="py-2 pr-3">Sprints</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((row) => (
                    <tr key={row.user_id} className="border-b border-zinc-100">
                      <td className="py-2 pr-3 font-medium">{row.username}</td>
                      <td className="py-2 pr-3">{row.tasks_completed}</td>
                      <td className="py-2 pr-3">{row.tasks_pending}</td>
                      <td className="py-2 pr-3">{row.tasks_delayed}</td>
                      <td className="py-2 pr-3">{row.prs_linked}</td>
                      <td className="py-2 pr-3">{row.prs_merged}</td>
                      <td className="py-2 pr-3">{row.issues_closed}</td>
                      <td className="py-2 pr-3">{row.estimated_hours}</td>
                      <td className="py-2 pr-3">{row.actual_hours}</td>
                      <td className="py-2 pr-3">{row.sprints_participated}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
