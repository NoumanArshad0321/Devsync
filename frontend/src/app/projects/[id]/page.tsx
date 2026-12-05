// Phase 3 — project details page.
// Shows the project, its real progress (GET /projects/{id}/progress/),
// members, milestones and task list. The "New task" form is shown only
// to the project's manager (checked from the real member list); everyone
// else sees the tasks read-only. Creating a task needs an assignee chosen
// from the project members — the backend rejects assignees who are not
// members, so the form only offers members.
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
import { projectsApi, tasksApi } from "@/lib/services";
import { formatDate } from "@/lib/utils";
import type { Milestone, Project, ProjectMember, ProjectProgress, Task } from "@/lib/types";

const taskSchema = z.object({
  title: z.string().min(1, "Task title is required."),
  description: z.string().optional(),
  priority: z.enum(["low", "medium", "high", "critical"]),
  assignee: z.string().optional(),
  estimated_hours: z.string().optional(),
  due_date: z.string().optional(),
});

type TaskForm = z.infer<typeof taskSchema>;

export default function ProjectDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [progress, setProgress] = useState<ProjectProgress | null>(null);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [milestones, setMilestones] = useState<Milestone[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<TaskForm>({
    resolver: zodResolver(taskSchema),
    defaultValues: { priority: "medium" },
  });

  async function load() {
    setError(null);
    try {
      const [p, prog, ms, mls, ts] = await Promise.all([
        projectsApi.get(projectId),
        projectsApi.progress(projectId),
        projectsApi.members(projectId),
        projectsApi.milestones(projectId),
        tasksApi.list(projectId),
      ]);
      setProject(p);
      setProgress(prog);
      setMembers(ms);
      setMilestones(mls);
      setTasks(ts);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load this project."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  const isManager = user ? canManageProject(members, user.id) : false;

  async function onCreateTask(data: TaskForm) {
    setFormError(null);
    try {
      await tasksApi.create(projectId, {
        title: data.title,
        description: data.description ?? "",
        priority: data.priority,
        assignee: data.assignee ? Number(data.assignee) : null,
        estimated_hours: data.estimated_hours ? Number(data.estimated_hours) : null,
        due_date: data.due_date || null,
      });
      reset({ priority: "medium" });
      setShowForm(false);
      await load();
    } catch (err) {
      setFormError(apiErrorMessage(err, "Could not create the task."));
    }
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !project || !progress ? (
        <LoadingState label="Loading project…" />
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">{project.name}</h1>
              <p className="mt-1 text-sm text-zinc-500">
                {project.description || "No description yet."}
              </p>
            </div>
            <div className="flex gap-2">
              <Badge>{project.status.replace("_", " ")}</Badge>
              <Link href={`/projects/${project.id}/sprints`}>
                <Button variant="outline">Sprints</Button>
              </Link>
              <Link href={`/projects/${project.id}/github`}>
                <Button variant="outline">GitHub</Button>
              </Link>
              <Link href={`/projects/${project.id}/analytics`}>
                <Button variant="outline">Analytics</Button>
              </Link>
              <Link href={`/projects/${project.id}/reports`}>
                <Button variant="outline">Reports</Button>
              </Link>
              <Link href={`/projects/${project.id}/requirements`}>
                <Button variant="outline">Requirements</Button>
              </Link>
              <Link href={`/projects/${project.id}/risk`}>
                <Button variant="outline">Risk</Button>
              </Link>
              <Link href={`/projects/${project.id}/workload`}>
                <Button variant="outline">Workload</Button>
              </Link>
              <Link href={`/projects/${project.id}/board`}>
                <Button>Open board</Button>
              </Link>
            </div>
          </div>

          <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "Total tasks", value: progress.total_tasks },
              { label: "Completed", value: progress.completed_tasks },
              { label: "Overdue", value: progress.overdue_tasks },
              { label: "Blocked", value: progress.blocked_tasks },
            ].map(({ label, value }) => (
              <Card key={label}>
                <CardHeader>
                  <CardTitle className="text-sm font-medium text-zinc-500">{label}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-3xl font-bold">{value}</p>
                </CardContent>
              </Card>
            ))}
          </div>
          <div className="mt-4">
            <div className="h-2 overflow-hidden rounded-full bg-zinc-100">
              <div className="h-full bg-zinc-900" style={{ width: `${progress.progress_percent}%` }} />
            </div>
            <p className="mt-1 text-xs text-zinc-500">{progress.progress_percent}% complete</p>
          </div>

          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Members ({members.length})</CardTitle>
              </CardHeader>
              <CardContent>
                {members.length === 0 ? (
                  <p className="text-sm text-zinc-500">No members yet.</p>
                ) : (
                  <ul className="flex flex-col gap-2">
                    {members.map((m) => (
                      <li key={m.id} className="flex items-center justify-between text-sm">
                        <span>
                          {m.username} <span className="text-zinc-400">({m.email})</span>
                        </span>
                        <Badge color={m.role === "manager" ? "blue" : "zinc"}>{m.role}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Milestones ({milestones.length})</CardTitle>
              </CardHeader>
              <CardContent>
                {milestones.length === 0 ? (
                  <p className="text-sm text-zinc-500">No milestones yet.</p>
                ) : (
                  <ul className="flex flex-col gap-2">
                    {milestones.map((m) => (
                      <li key={m.id} className="flex items-center justify-between text-sm">
                        <span>{m.title}</span>
                        <span className="text-zinc-500">
                          {m.status.replace("_", " ")} · due {formatDate(m.due_date)}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="mt-8 flex items-center justify-between">
            <h2 className="text-lg font-semibold">Tasks ({tasks.length})</h2>
            {isManager ? (
              <Button variant="outline" onClick={() => setShowForm((v) => !v)}>
                {showForm ? "Cancel" : "New task"}
              </Button>
            ) : null}
          </div>

          {showForm && isManager ? (
            <Card className="mt-4">
              <CardContent className="pt-5">
                <form onSubmit={handleSubmit(onCreateTask)} className="flex flex-col gap-4">
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="title">Task title</Label>
                    <Input id="title" {...register("title")} />
                    <FieldError message={errors.title?.message} />
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="description">Description</Label>
                    <Textarea id="description" {...register("description")} />
                  </div>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="priority">Priority</Label>
                      <Select id="priority" {...register("priority")}>
                        <option value="low">Low</option>
                        <option value="medium">Medium</option>
                        <option value="high">High</option>
                        <option value="critical">Critical</option>
                      </Select>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="assignee">Assignee</Label>
                      <Select id="assignee" {...register("assignee")}>
                        <option value="">Unassigned</option>
                        {members.map((m) => (
                          <option key={m.id} value={m.user}>
                            {m.username}
                          </option>
                        ))}
                      </Select>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="estimated_hours">Est. hours</Label>
                      <Input id="estimated_hours" type="number" min="0" step="0.5" {...register("estimated_hours")} />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="due_date">Due date</Label>
                      <Input id="due_date" type="date" {...register("due_date")} />
                    </div>
                  </div>
                  {formError ? (
                    <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
                      {formError}
                    </p>
                  ) : null}
                  <Button type="submit" disabled={isSubmitting} className="self-start">
                    {isSubmitting ? "Creating…" : "Create task"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}

          {tasks.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                title="No tasks yet"
                description="Create your first task to start tracking work on this project."
              />
            </div>
          ) : (
            <ul className="mt-4 flex flex-col gap-2">
              {tasks.map((task) => (
                <li key={task.id} className="flex items-center justify-between gap-3 rounded-md border border-zinc-200 px-4 py-3">
                  <Link
                    href={`/projects/${project.id}/tasks/${task.id}`}
                    className="text-sm font-medium hover:underline"
                  >
                    {task.title}
                  </Link>
                  <span className="flex shrink-0 items-center gap-2">
                    {task.is_overdue ? <Badge color="red">Overdue</Badge> : null}
                    <Badge color="zinc">{task.status.replace("_", " ")}</Badge>
                    <Badge>{task.priority}</Badge>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </AppShell>
  );
}
