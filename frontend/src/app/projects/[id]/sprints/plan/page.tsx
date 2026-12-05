// Phase 5 — AI sprint planning assistant page.
// The manager enters a duration and goals; the backend asks Gemini
// (or the rule-based planner when Gemini is unavailable) and returns
// a DRAFT. Nothing is created until the manager approves — approval
// is what creates the sprint and assigns the tasks. The plan's source
// is shown honestly: "AI-assisted" vs "Rule-based fallback", with the
// dropped items the server rejected and why.
"use client";

import { use, useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { FieldError, Input, Label, Textarea } from "@/components/ui/form";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManageProject } from "@/lib/permissions";
import { planSourceLabel, planSourceNote } from "@/lib/phase5";
import { projectsApi, sprintsApi } from "@/lib/services";
import { formatDate } from "@/lib/utils";
import type { Project, ProjectMember, SprintPlan } from "@/lib/types";

const planSchema = z.object({
  duration_days: z.coerce.number().int().min(1, "Duration must be at least 1 day.").max(60),
  goals: z.string().optional(),
});

type PlanForm = z.infer<typeof planSchema>;

export default function SprintPlanPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [plans, setPlans] = useState<SprintPlan[]>([]);
  const [current, setCurrent] = useState<SprintPlan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [planName, setPlanName] = useState("");

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<PlanForm>({
    resolver: zodResolver(planSchema),
    defaultValues: { duration_days: 14 },
  });

  const isManager = user ? canManageProject(members, user.id) : false;

  async function load() {
    setError(null);
    try {
      const [p, ms, ps] = await Promise.all([
        projectsApi.get(projectId),
        projectsApi.members(projectId),
        sprintsApi.listPlans(projectId),
      ]);
      setProject(p);
      setMembers(ms);
      setPlans(ps);
      const draft = ps.find((plan) => plan.status === "draft");
      if (draft) setCurrent(draft);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load sprint planning."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  async function onPlan(data: PlanForm) {
    setActionError(null);
    try {
      const plan = await sprintsApi.planAi(projectId, {
        duration_days: data.duration_days,
        goals: data.goals || "",
      });
      setCurrent(plan);
      setPlans((prev) => [plan, ...prev]);
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not create a plan."));
    }
  }

  async function onApprove(plan: SprintPlan) {
    setActionError(null);
    try {
      const approved = await sprintsApi.approvePlan(plan.id, planName || undefined);
      setCurrent(approved);
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not approve the plan."));
    }
  }

  async function onReject(plan: SprintPlan) {
    setActionError(null);
    try {
      const rejected = await sprintsApi.rejectPlan(plan.id);
      setCurrent(rejected);
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not reject the plan."));
    }
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !project ? (
        <LoadingState label="Loading sprint planning…" />
      ) : (
        <>
          <h1 className="text-2xl font-bold">Sprint planning — {project.name}</h1>
          <p className="mt-1 text-sm text-zinc-500">
            Ask for a proposed sprint. The assistant uses your real project data only. The result is a draft —
            a manager approves it before anything is created.
          </p>
          {actionError && <p className="mt-4 text-sm text-red-600">{actionError}</p>}

          {isManager ? (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>New plan</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleSubmit(onPlan)} className="grid gap-4">
                  <div>
                    <Label htmlFor="duration_days">Sprint duration (days)</Label>
                    <Input id="duration_days" type="number" {...register("duration_days")} />
                    <FieldError message={errors.duration_days?.message} />
                  </div>
                  <div>
                    <Label htmlFor="goals">Goals</Label>
                    <Textarea
                      id="goals"
                      {...register("goals")}
                      placeholder="e.g. Ship the beta: login fixes, onboarding polish, and the dashboard."
                    />
                  </div>
                  <Button type="submit" disabled={isSubmitting}>
                    {isSubmitting ? "Planning…" : "Generate plan"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : (
            <p className="mt-6 text-sm text-zinc-500">
              Only a project manager can generate or approve sprint plans.
            </p>
          )}

          {current && (
            <Card className="mt-6">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle>
                    {current.status === "approved"
                      ? "Approved plan"
                      : current.status === "rejected"
                        ? "Rejected plan"
                        : "Draft plan"}
                  </CardTitle>
                  <Badge color={current.source === "ai" ? "green" : "amber"}>
                    {planSourceLabel(current.source)}
                  </Badge>
                </div>
                <p className="mt-1 text-sm text-zinc-500">{planSourceNote(current.source)}</p>
                <p className="mt-1 text-xs text-zinc-500">
                  {current.duration_days} days · created {formatDate(current.created_at)}
                  {current.sprint ? ` · sprint #${current.sprint}` : ""}
                </p>
              </CardHeader>
              <CardContent>
                {current.plan_json.objectives.length > 0 && (
                  <>
                    <h3 className="font-medium">Objectives</h3>
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
                      {current.plan_json.objectives.map((o, i) => (
                        <li key={i}>{o}</li>
                      ))}
                    </ul>
                  </>
                )}
                {current.plan_json.assignments.length > 0 ? (
                  <>
                    <h3 className="mt-4 font-medium">Suggested assignments</h3>
                    <ul className="mt-1 space-y-1 text-sm">
                      {current.plan_json.assignments.map((a) => (
                        <li key={`${a.task_id}-${a.developer_id}`}>
                          {a.task_title ?? `Task #${a.task_id}`} →{" "}
                          {a.developer_username ?? `developer #${a.developer_id}`} · {a.estimated_hours}h
                        </li>
                      ))}
                    </ul>
                  </>
                ) : (
                  <p className="mt-4 text-sm text-zinc-500">No tasks were suggested.</p>
                )}
                {current.plan_json.blockers.length > 0 && (
                  <>
                    <h3 className="mt-4 font-medium">Potential blockers</h3>
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
                      {current.plan_json.blockers.map((b, i) => (
                        <li key={i}>{b}</li>
                      ))}
                    </ul>
                  </>
                )}
                {current.plan_json.dropped.length > 0 && (
                  <div className="mt-4 rounded-md bg-amber-50 p-3 text-sm">
                    <p className="font-medium">Dropped by validation</p>
                    <ul className="mt-1 list-disc space-y-1 pl-5">
                      {current.plan_json.dropped.map((d, i) => (
                        <li key={i}>
                          {d.task_id ? `Task #${d.task_id}` : "An item"} — {d.reason}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {current.status === "draft" && isManager && (
                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <Input
                      aria-label="Sprint name"
                      placeholder="Sprint name (optional)"
                      value={planName}
                      onChange={(e) => setPlanName(e.target.value)}
                      className="max-w-xs"
                    />
                    <Button onClick={() => void onApprove(current)}>Approve — create sprint</Button>
                    <Button variant="outline" onClick={() => void onReject(current)}>
                      Reject
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {plans.length > 0 && (
            <div className="mt-6">
              <h2 className="text-lg font-semibold">Previous plans</h2>
              <ul className="mt-2 space-y-2 text-sm">
                {plans.map((p) => (
                  <li key={p.id}>
                    <button
                      type="button"
                      onClick={() => setCurrent(p)}
                      className="text-left hover:underline"
                    >
                      {formatDate(p.created_at)} · {planSourceLabel(p.source)} · {p.status}
                      {p.goals ? ` · ${p.goals.slice(0, 60)}` : ""}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {plans.length === 0 && !current && (
            <EmptyState
              title="No plans yet"
              description="Generate a plan above. Without a Gemini key the planner falls back to rules — and says so."
            />
          )}
        </>
      )}
    </AppShell>
  );
}
