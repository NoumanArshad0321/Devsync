// Phase 3 — Kanban board page.
// Loads the project and its tasks, renders the board, and persists every
// move through PATCH /tasks/{id}/status/. After a successful move the
// tasks are reloaded from the server, so what you see after a refresh is
// exactly what the database holds — this is the Phase 3 exit criterion.
"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { KanbanBoard } from "@/components/kanban-board";
import { ErrorState, LoadingState } from "@/components/ui/card";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { projectsApi, tasksApi } from "@/lib/services";
import type { Project, Task, TaskStatus } from "@/lib/types";

export default function BoardPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [tasks, setTasks] = useState<Task[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setError(null);
    try {
      const [p, ts] = await Promise.all([
        projectsApi.get(projectId),
        tasksApi.list(projectId),
      ]);
      setProject(p);
      setTasks(ts);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load the board."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  // Persist a Kanban move, then reload from the server. The reload is
  // deliberate: it proves the move survived and keeps the board honest.
  async function handleStatusChange(taskId: number, status: TaskStatus) {
    await tasksApi.changeStatus(taskId, status);
    const fresh = await tasksApi.list(projectId);
    setTasks(fresh);
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !project || tasks === null ? (
        <LoadingState label="Loading board…" />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">{project.name}</h1>
              <p className="mt-1 text-sm text-zinc-500">
                Drag a card to another column to change its status. Moves are saved
                immediately and survive a refresh.
              </p>
            </div>
            <Link href={`/projects/${project.id}`} className="text-sm font-medium underline">
              Back to project details
            </Link>
          </div>
          <div className="mt-6">
            <KanbanBoard projectId={project.id} tasks={tasks} onStatusChange={handleStatusChange} />
          </div>
        </>
      )}
    </AppShell>
  );
}
