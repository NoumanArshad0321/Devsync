// Phase 4 — workload analytics page.
// Two parts, both from the real API:
//   1. A per-developer table: open tasks, assigned hours, capacity,
//      free hours and utilisation — contribution indicators, not a
//      productivity score (see IMPLEMENTATION_PLAN.md §7.3).
//   2. Recommendations: pick an existing task (or describe a new one),
//      get the top 3 candidates with their reasoning, and approve or
//      reject. Approving is what assigns the task — the engine itself
//      never assigns anyone.
"use client";

import { use, useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { FieldError, Input, Label, Select } from "@/components/ui/form";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { parseSkillsList, utilisationPercent } from "@/lib/intelligence";
import { canManageProject } from "@/lib/permissions";
import { projectsApi, tasksApi, workloadApi } from "@/lib/services";
import type { ProjectMember, RecommendResponse, Task, WorkloadRecommendation, WorkloadRow } from "@/lib/types";

const recommendSchema = z.object({
  task_id: z.string().optional(),
  title: z.string().optional(),
  estimated_hours: z.string().optional(),
  required_skills: z.string().optional(),
});

type RecommendForm = z.infer<typeof recommendSchema>;

export default function WorkloadPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [rows, setRows] = useState<WorkloadRow[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [pending, setPending] = useState<WorkloadRecommendation[]>([]);
  const [result, setResult] = useState<RecommendResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);

  const {
    register, handleSubmit, watch,
    formState: { errors, isSubmitting },
  } = useForm<RecommendForm>({ resolver: zodResolver(recommendSchema), defaultValues: {} });
  const chosenTaskId = watch("task_id");

  async function load() {
    setError(null);
    try {
      const [summary, ts, ms, recs] = await Promise.all([
        workloadApi.summary(projectId),
        tasksApi.list(projectId),
        projectsApi.members(projectId),
        workloadApi.listRecommendations(projectId),
      ]);
      setRows(summary);
      setTasks(ts);
      setMembers(ms);
      setPending(recs.filter((r) => r.status === "pending"));
      setLoaded(true);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load workload data."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  const isManager = user ? canManageProject(members, user.id) : false;

  async function onRecommend(data: RecommendForm) {
    setFormError(null);
    setResult(null);
    try {
      const payload: { task_id?: number; title?: string; estimated_hours?: number; required_skills?: string[] } = {};
      if (data.task_id) {
        payload.task_id = Number(data.task_id);
      } else {
        if (!data.title) {
          setFormError("Pick an existing task, or type a title for a new task.");
          return;
        }
        payload.title = data.title;
        payload.estimated_hours = data.estimated_hours ? Number(data.estimated_hours) : 0;
        payload.required_skills = parseSkillsList(data.required_skills ?? "");
      }
      const res = await workloadApi.recommend(projectId, payload);
      setResult(res);
      await load();
    } catch (err) {
      setFormError(apiErrorMessage(err, "Could not get recommendations."));
    }
  }

  async function decide(rec: WorkloadRecommendation, approve: boolean) {
    try {
      if (approve) await workloadApi.approve(rec.id);
      else await workloadApi.reject(rec.id);
      await load();
      setResult(null);
    } catch (err) {
      setFormError(apiErrorMessage(err, "Could not record that decision."));
    }
  }

  function renderRecommendation(rec: WorkloadRecommendation) {
    const r = rec.reason_json;
    return (
      <Card key={rec.id}>
        <CardContent className="pt-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold">
              {rec.recommended_username}
              {typeof r.suitability === "number" ? (
                <span className="ml-2 text-xs font-normal text-zinc-400">
                  suitability {Math.round(r.suitability * 100)}%
                </span>
              ) : null}
            </p>
            <Badge color={rec.status === "approved" ? "green" : rec.status === "rejected" ? "red" : "amber"}>
              {rec.status}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-zinc-600">{r.explanation ?? ""}</p>
          <p className="mt-1 text-xs text-zinc-500">
            {typeof r.available_hours === "number" ? `${r.available_hours}h free` : ""}
            {typeof r.open_task_count === "number" ? ` · ${r.open_task_count} open task(s)` : ""}
            {r.matched_skills?.length ? ` · matches ${r.matched_skills.join(", ")}` : ""}
          </p>
          {rec.status === "pending" && isManager ? (
            <div className="mt-3 flex gap-2">
              <Button onClick={() => void decide(rec, true)}>Approve &amp; assign</Button>
              <Button variant="outline" onClick={() => void decide(rec, false)}>Reject</Button>
            </div>
          ) : null}
        </CardContent>
      </Card>
    );
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !loaded ? (
        <LoadingState label="Loading workload…" />
      ) : (
        <>
          <h1 className="text-2xl font-bold">Workload</h1>
          <p className="mt-1 text-sm text-zinc-500">
            Who is carrying how much — and who should take the next task. These are workload
            indicators, not a ranking of developers.
          </p>

          <h2 className="mt-8 text-lg font-semibold">Workload by developer</h2>
          {rows.length === 0 ? (
            <div className="mt-4"><EmptyState title="No members yet" description="Add members to the project to see their workload." /></div>
          ) : (
            <div className="mt-4 flex flex-col gap-3">
              {rows.map((row) => (
                <Card key={row.user_id}>
                  <CardContent className="pt-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold">
                        {row.username} <span className="text-xs font-normal text-zinc-400">({row.role})</span>
                      </p>
                      <p className="text-sm">
                        {row.assigned_hours}h / {row.capacity_hours}h
                        <span className="text-zinc-400"> ({utilisationPercent(row.assigned_hours, row.capacity_hours)}% used, {row.available_hours}h free)</span>
                      </p>
                    </div>
                    <div className="mt-2 h-2 overflow-hidden rounded-full bg-zinc-100">
                      <div className="h-full bg-zinc-900" style={{ width: `${Math.min(100, utilisationPercent(row.assigned_hours, row.capacity_hours))}%` }} />
                    </div>
                    <p className="mt-2 text-xs text-zinc-500">
                      {row.open_task_count} open task(s) · {row.completed_count} completed · {row.on_time_count} on time
                      {row.skills.length ? ` · skills: ${row.skills.join(", ")}` : ""}
                    </p>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {isManager ? (
            <>
              <h2 className="mt-8 text-lg font-semibold">Recommend someone for a task</h2>
              <Card className="mt-4">
                <CardContent className="pt-5">
                  <form onSubmit={handleSubmit(onRecommend)} className="flex flex-col gap-4">
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="task_id">Existing task</Label>
                      <Select id="task_id" {...register("task_id")}>
                        <option value="">— or describe a new task below —</option>
                        {tasks.filter((t) => t.status !== "completed").map((t) => (
                          <option key={t.id} value={t.id}>{t.title}</option>
                        ))}
                      </Select>
                    </div>
                    {!chosenTaskId ? (
                      <div className="grid gap-3 sm:grid-cols-3">
                        <div className="flex flex-col gap-1.5">
                          <Label htmlFor="title">New task title</Label>
                          <Input id="title" {...register("title")} />
                        </div>
                        <div className="flex flex-col gap-1.5">
                          <Label htmlFor="estimated_hours">Est. hours</Label>
                          <Input id="estimated_hours" type="number" min="0" step="0.5" {...register("estimated_hours")} />
                        </div>
                        <div className="flex flex-col gap-1.5">
                          <Label htmlFor="required_skills">Required skills (comma-separated)</Label>
                          <Input id="required_skills" placeholder="react, python" {...register("required_skills")} />
                        </div>
                      </div>
                    ) : null}
                    {formError ? (
                      <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{formError}</p>
                    ) : null}
                    <FieldError message={errors.title?.message} />
                    <Button type="submit" disabled={isSubmitting} className="self-start">
                      {isSubmitting ? "Recommending…" : "Get recommendations"}
                    </Button>
                  </form>
                </CardContent>
              </Card>
            </>
          ) : null}

          {result ? (
            <>
              <h2 className="mt-8 text-lg font-semibold">
                Recommendations for “{result.task_title}”
              </h2>
              {result.recommendations.length === 0 ? (
                <p className="mt-2 text-sm text-zinc-500">
                  No one can take this task — every developer is already full. Lower the estimate or wait for capacity to free up.
                </p>
              ) : (
                <div className="mt-4 flex flex-col gap-3">
                  {result.recommendations.map((rec) => renderRecommendation(rec))}
                </div>
              )}
              {result.excluded.length > 0 ? (
                <p className="mt-3 text-sm text-zinc-500">
                  Not recommended: {result.excluded.map((e) => `${e.username} (${e.reason})`).join("; ")}
                </p>
              ) : null}
            </>
          ) : null}

          <h2 className="mt-8 text-lg font-semibold">Pending recommendations ({pending.length})</h2>
          {pending.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">Nothing waiting for a decision.</p>
          ) : (
            <div className="mt-4 flex flex-col gap-3">
              {pending.map((rec) => renderRecommendation(rec))}
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
