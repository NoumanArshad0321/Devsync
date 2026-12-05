// Phase 5 — sprint management page.
// Lists the project's sprints with live progress, lets a manager
// create a sprint (dates + goal), add or remove tasks, and start or
// complete a sprint. Progress comes from the sprint's own tasks —
// nothing is estimated here. The AI planning assistant lives on the
// sibling /plan page; this page is the manual view.
"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { FieldError, Input, Label, Select, Textarea } from "@/components/ui/form";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManageProject } from "@/lib/permissions";
import { sprintProgressPercent } from "@/lib/phase5";
import { projectsApi, sprintsApi, tasksApi } from "@/lib/services";
import { formatDate } from "@/lib/utils";
import type { Project, ProjectMember, Sprint, SprintReport, Task } from "@/lib/types";

const sprintSchema = z.object({
  name: z.string().min(1, "Sprint name is required."),
  goal: z.string().optional(),
  start_date: z.string().optional(),
  end_date: z.string().optional(),
  status: z.enum(["planned", "active"]),
});

type SprintForm = z.infer<typeof sprintSchema>;

function statusColor(status: string): "green" | "amber" | "red" | "zinc" {
  return status === "active" ? "green" : status === "completed" ? "zinc" : status === "cancelled" ? "red" : "amber";
}

export default function SprintsPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [sprints, setSprints] = useState<Sprint[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [reports, setReports] = useState<Record<number, SprintReport>>({});
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [addTaskFor, setAddTaskFor] = useState<Record<number, string>>({});

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<SprintForm>({
    resolver: zodResolver(sprintSchema),
    defaultValues: { status: "planned" },
  });

  const isManager = user ? canManageProject(members, user.id) : false;

  async function load() {
    setError(null);
    try {
      const [p, ms, ss, ts] = await Promise.all([
        projectsApi.get(projectId),
        projectsApi.members(projectId),
        sprintsApi.list(projectId),
        tasksApi.list(projectId),
      ]);
      setProject(p);
      setMembers(ms);
      setSprints(ss);
      setTasks(ts);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load sprints."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  async function onCreate(data: SprintForm) {
    setFormError(null);
    try {
      await sprintsApi.create(projectId, {
        name: data.name,
        goal: data.goal || "",
        start_date: data.start_date || null,
        end_date: data.end_date || null,
        status: data.status,
      });
      reset();
      setShowForm(false);
      await load();
    } catch (err) {
      setFormError(apiErrorMessage(err, "Could not create the sprint."));
    }
  }

  async function onStatus(sprint: Sprint, status: "active" | "completed") {
    setActionError(null);
    try {
      await sprintsApi.update(sprint.id, { status });
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not change the sprint status."));
    }
  }

  async function onReport(sprint: Sprint) {
    setActionError(null);
    try {
      const report = await sprintsApi.report(sprint.id);
      setReports((prev) => ({ ...prev, [sprint.id]: report }));
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not load the sprint report."));
    }
  }

  async function onAddTask(sprint: Sprint) {
    const taskId = Number(addTaskFor[sprint.id]);
    if (!taskId) return;
    setActionError(null);
    try {
      await sprintsApi.addTask(sprint.id, taskId);
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not add the task to the sprint."));
    }
  }

  async function onRemoveTask(sprint: Sprint, taskId: number) {
    setActionError(null);
    try {
      await sprintsApi.removeTask(sprint.id, taskId);
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not remove the task from the sprint."));
    }
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !project ? (
        <LoadingState label="Loading sprints…" />
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">Sprints — {project.name}</h1>
              <p className="mt-1 text-sm text-zinc-500">
                A sprint groups tasks for a fixed period. Its progress feeds the risk score — a sprint that is
                behind plan raises the sprint-deviation factor.
              </p>
            </div>
            <div className="flex gap-2">
              <Link href={`/projects/${project.id}/sprints/plan`}>
                <Button variant="outline">Plan with AI</Button>
              </Link>
              {isManager && (
                <Button onClick={() => setShowForm((v) => !v)}>
                  {showForm ? "Cancel" : "New sprint"}
                </Button>
              )}
            </div>
          </div>
          {actionError && <p className="mt-4 text-sm text-red-600">{actionError}</p>}

          {showForm && isManager && (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>New sprint</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleSubmit(onCreate)} className="grid gap-4">
                  <div>
                    <Label htmlFor="name">Name</Label>
                    <Input id="name" {...register("name")} placeholder="Sprint 1 — Beta" />
                    <FieldError message={errors.name?.message} />
                  </div>
                  <div>
                    <Label htmlFor="goal">Goal</Label>
                    <Textarea id="goal" {...register("goal")} placeholder="What should this sprint achieve?" />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <Label htmlFor="start_date">Start date</Label>
                      <Input id="start_date" type="date" {...register("start_date")} />
                    </div>
                    <div>
                      <Label htmlFor="end_date">End date</Label>
                      <Input id="end_date" type="date" {...register("end_date")} />
                    </div>
                  </div>
                  <div>
                    <Label htmlFor="status">Status</Label>
                    <Select id="status" {...register("status")}>
                      <option value="planned">Planned</option>
                      <option value="active">Active</option>
                    </Select>
                    <p className="mt-1 text-xs text-zinc-500">
                      Only one sprint can be active at a time — the server enforces this.
                    </p>
                  </div>
                  {formError && <p className="text-sm text-red-600">{formError}</p>}
                  <Button type="submit" disabled={isSubmitting}>
                    {isSubmitting ? "Creating…" : "Create sprint"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}

          <div className="mt-6 grid gap-4">
            {sprints.length === 0 ? (
              <EmptyState
                title="No sprints yet"
                description="Create a sprint to group tasks into a time-boxed plan. Until a sprint exists, the risk score's sprint-deviation factor is 0."
              />
            ) : (
              sprints.map((sprint) => {
                const percent = sprintProgressPercent(sprint.completed_task_count, sprint.task_count);
                const report = reports[sprint.id];
                const inSprint = new Set(sprint.tasks.map((t) => t.task));
                const addable = tasks.filter((t) => !inSprint.has(t.id) && t.status !== "completed");
                return (
                  <Card key={sprint.id}>
                    <CardHeader>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <CardTitle>{sprint.name}</CardTitle>
                        <Badge color={statusColor(sprint.status)}>{sprint.status}</Badge>
                      </div>
                      {sprint.goal && <p className="mt-1 text-sm text-zinc-500">{sprint.goal}</p>}
                      <p className="mt-1 text-xs text-zinc-500">
                        {sprint.start_date ? formatDate(sprint.start_date) : "No start date"} —{" "}
                        {sprint.end_date ? formatDate(sprint.end_date) : "no end date"} ·{" "}
                        {sprint.completed_task_count}/{sprint.task_count} tasks done
                      </p>
                    </CardHeader>
                    <CardContent>
                      <div className="h-2 overflow-hidden rounded-full bg-zinc-100">
                        <div className="h-full bg-zinc-900" style={{ width: `${percent}%` }} />
                      </div>
                      <p className="mt-1 text-xs text-zinc-500">{percent}% complete</p>

                      {sprint.tasks.length > 0 && (
                        <ul className="mt-3 space-y-1 text-sm">
                          {sprint.tasks.map((t) => (
                            <li key={t.task} className="flex items-center justify-between gap-2">
                              <span>
                                {t.task_title} <span className="text-zinc-500">({t.task_status})</span>
                              </span>
                              {isManager && sprint.status !== "completed" && (
                                <button
                                  type="button"
                                  onClick={() => void onRemoveTask(sprint, t.task)}
                                  className="text-xs text-red-600 hover:underline"
                                >
                                  Remove
                                </button>
                              )}
                            </li>
                          ))}
                        </ul>
                      )}

                      {report && (
                        <div className="mt-3 rounded-md bg-zinc-50 p-3 text-sm">
                          <p className="font-medium">
                            Report: {report.completed_tasks} completed, {report.pending_tasks} pending —{" "}
                            {report.progress_percent}% done
                          </p>
                          {report.pending.length > 0 && (
                            <p className="mt-1 text-zinc-500">
                              Still open: {report.pending.map((t) => t.task_title).join(", ")}
                            </p>
                          )}
                        </div>
                      )}

                      <div className="mt-4 flex flex-wrap gap-2">
                        <Button variant="outline" onClick={() => void onReport(sprint)}>
                          {report ? "Refresh report" : "View report"}
                        </Button>
                        {isManager && sprint.status === "planned" && (
                          <Button variant="outline" onClick={() => void onStatus(sprint, "active")}>
                            Start sprint
                          </Button>
                        )}
                        {isManager && sprint.status === "active" && (
                          <Button variant="outline" onClick={() => void onStatus(sprint, "completed")}>
                            Complete sprint
                          </Button>
                        )}
                        {isManager && sprint.status !== "completed" && addable.length > 0 && (
                          <span className="flex items-center gap-2">
                            <Select
                              aria-label="Task to add"
                              value={addTaskFor[sprint.id] ?? ""}
                              onChange={(e) =>
                                setAddTaskFor((prev) => ({ ...prev, [sprint.id]: e.target.value }))
                              }
                            >
                              <option value="">Add a task…</option>
                              {addable.map((t) => (
                                <option key={t.id} value={t.id}>
                                  {t.title}
                                </option>
                              ))}
                            </Select>
                            <Button variant="outline" onClick={() => void onAddTask(sprint)}>
                              Add
                            </Button>
                          </span>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                );
              })
            )}
          </div>
        </>
      )}
    </AppShell>
  );
}
