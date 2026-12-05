// Phase 3 — main dashboard.
// Every number on this page comes from the Phase 2 API and nothing else:
// projects from GET /projects/, per-project counts from
// GET /projects/{id}/progress/, and "my tasks" from the real task lists
// filtered by the signed-in user. There are no invented statistics here —
// if the backend returns zero projects, the dashboard says zero.
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { projectsApi, tasksApi } from "@/lib/services";
import type { Project, ProjectProgress, Task } from "@/lib/types";

interface ProjectRow {
  project: Project;
  progress: ProjectProgress;
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<ProjectRow[] | null>(null);
  const [myTasks, setMyTasks] = useState<Task[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setError(null);
    try {
      const projects = await projectsApi.list();
      // Progress is fetched per project from the real endpoint — the
      // dashboard never computes counts from a different source than the
      // project page, so the two pages cannot disagree.
      const withProgress = await Promise.all(
        projects.map(async (project) => ({
          project,
          progress: await projectsApi.progress(project.id),
        })),
      );
      setRows(withProgress);
      const allTasks = (
        await Promise.all(projects.map((p) => tasksApi.list(p.id)))
      ).flat();
      setMyTasks(allTasks.filter((t) => t.assignee === user?.id && t.status !== "completed"));
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load your dashboard."));
    }
  }

  useEffect(() => {
    if (user) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const totals = rows?.reduce(
    (acc, r) => ({
      total: acc.total + r.progress.total_tasks,
      completed: acc.completed + r.progress.completed_tasks,
      overdue: acc.overdue + r.progress.overdue_tasks,
      blocked: acc.blocked + r.progress.blocked_tasks,
    }),
    { total: 0, completed: 0, overdue: 0, blocked: 0 },
  ) ?? { total: 0, completed: 0, overdue: 0, blocked: 0 };

  return (
    <AppShell>
      <h1 className="text-2xl font-bold">Dashboard</h1>
      <p className="mt-1 text-sm text-zinc-500">
        Welcome back{user ? `, ${user.first_name || user.username}` : ""}. Here is what is
        happening across your projects.
      </p>

      {error ? (
        <div className="mt-6">
          <ErrorState message={error} onRetry={() => void load()} />
        </div>
      ) : rows === null ? (
        <LoadingState label="Loading your projects…" />
      ) : (
        <>
          <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "Projects", value: rows.length },
              { label: "Total tasks", value: totals.total },
              { label: "Completed", value: totals.completed },
              { label: "Overdue", value: totals.overdue },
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
          {totals.blocked > 0 ? (
            <p className="mt-4 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">
              {totals.blocked} task{totals.blocked === 1 ? " is" : "s are"} blocked across your
              projects — check the Kanban board to unblock them.
            </p>
          ) : null}

          <h2 className="mt-8 text-lg font-semibold">Your projects</h2>
          {rows.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                title="No projects yet"
                description="You are not a member of any project. Ask a project manager to add you, or create a project if you are a manager."
                action={
                  <Link href="/projects">
                    <Button size="sm">Go to Projects</Button>
                  </Link>
                }
              />
            </div>
          ) : (
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              {rows.map(({ project, progress }) => (
                <Card key={project.id}>
                  <CardHeader>
                    <div className="flex items-start justify-between gap-2">
                      <CardTitle>
                        <Link href={`/projects/${project.id}`} className="hover:underline">
                          {project.name}
                        </Link>
                      </CardTitle>
                      <Badge>{project.status.replace("_", " ")}</Badge>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm text-zinc-500">
                      {progress.completed_tasks} of {progress.total_tasks} tasks completed ·{" "}
                      {progress.overdue_tasks} overdue · {progress.blocked_tasks} blocked
                    </p>
                    <div className="mt-3 h-2 overflow-hidden rounded-full bg-zinc-100">
                      <div
                        className="h-full bg-zinc-900"
                        style={{ width: `${progress.progress_percent}%` }}
                      />
                    </div>
                    <p className="mt-1 text-xs text-zinc-500">{progress.progress_percent}% complete</p>
                    <Link href={`/projects/${project.id}/board`}>
                      <Button variant="outline" size="sm" className="mt-4">
                        Open board
                      </Button>
                    </Link>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          <h2 className="mt-8 text-lg font-semibold">Your open tasks</h2>
          {myTasks.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                title="No open tasks assigned to you"
                description="Tasks assigned to you will appear here."
              />
            </div>
          ) : (
            <ul className="mt-4 flex flex-col gap-2">
              {myTasks.map((task) => (
                <li key={task.id} className="flex items-center justify-between rounded-md border border-zinc-200 px-4 py-3">
                  <Link
                    href={`/projects/${task.project}/tasks/${task.id}`}
                    className="text-sm font-medium hover:underline"
                  >
                    {task.title}
                  </Link>
                  <span className="flex items-center gap-2">
                    {task.is_overdue ? <Badge color="red">Overdue</Badge> : null}
                    <Badge color="zinc">{task.status.replace("_", " ")}</Badge>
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
