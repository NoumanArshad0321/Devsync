// Phase 3 — the Kanban board.
// Native HTML5 drag-and-drop (no extra library): a card is draggable,
// a column accepts drops. On drop:
//   1. The card moves immediately (optimistic update via lib/kanban
//      moveTask) so the board feels instant.
//   2. PATCH /tasks/{id}/status/ persists the move (see lib/services
//      tasksApi.changeStatus). If that call fails, the board reloads from
//      the server and the card goes back — the server is the source of
//      truth, so a failed move can never look saved.
// A keyboard-accessible alternative is also provided: each card has a
// "Move to" select, so the board works without a mouse.
"use client";

import Link from "next/link";
import { useState } from "react";
import { TASK_STATUSES, TASK_STATUS_LABELS, type Task, type TaskStatus } from "@/lib/types";
import { groupTasksByStatus, moveTask } from "@/lib/kanban";
import { Badge } from "@/components/ui/card";
import { cn } from "@/lib/utils";

const PRIORITY_COLOR: Record<Task["priority"], "zinc" | "blue" | "amber" | "red"> = {
  low: "zinc",
  medium: "blue",
  high: "amber",
  critical: "red",
};

export function KanbanBoard({
  projectId,
  tasks,
  onStatusChange,
}: {
  projectId: number;
  tasks: Task[];
  onStatusChange: (taskId: number, status: TaskStatus) => Promise<void>;
}) {
  const [localTasks, setLocalTasks] = useState<Task[]>(tasks);
  const [draggingId, setDraggingId] = useState<number | null>(null);
  const [dropTarget, setDropTarget] = useState<TaskStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Keep local state in sync when the parent reloads tasks from the API.
  // (React keeps useState initial values only once, so this effect is how
  // a fresh server list replaces the optimistic one.)
  const [prevTasks, setPrevTasks] = useState(tasks);
  if (prevTasks !== tasks) {
    setPrevTasks(tasks);
    setLocalTasks(tasks);
  }

  const grouped = groupTasksByStatus(localTasks);

  async function handleDrop(status: TaskStatus) {
    setDropTarget(null);
    if (draggingId === null) return;
    const taskId = draggingId;
    setDraggingId(null);
    const task = localTasks.find((t) => t.id === taskId);
    if (!task || task.status === status) return;
    // Optimistic move first, persist second (see header comment).
    setLocalTasks((prev) => moveTask(prev, taskId, status));
    setError(null);
    try {
      await onStatusChange(taskId, status);
    } catch {
      // Roll back by asking the parent to reload — implemented by the
      // page passing a fresh tasks list after this error surfaces.
      setError("Could not move that task. The board was reloaded.");
      setLocalTasks(tasks);
    }
  }

  return (
    <div>
      {error ? (
        <p role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}
      <div className="flex gap-4 overflow-x-auto pb-4">
        {TASK_STATUSES.map((status) => (
          <section
            key={status}
            aria-label={TASK_STATUS_LABELS[status]}
            onDragOver={(e) => {
              e.preventDefault();
              setDropTarget(status);
            }}
            onDragLeave={() => setDropTarget((t) => (t === status ? null : t))}
            onDrop={(e) => {
              e.preventDefault();
              void handleDrop(status);
            }}
            className={cn(
              "w-64 shrink-0 rounded-lg border bg-zinc-50 p-3",
              dropTarget === status ? "border-zinc-900 bg-zinc-100" : "border-zinc-200",
            )}
          >
            <header className="mb-3 flex items-center justify-between px-1">
              <h2 className="text-sm font-semibold">{TASK_STATUS_LABELS[status]}</h2>
              <span className="rounded-full bg-zinc-200 px-2 py-0.5 text-xs font-medium">
                {grouped[status].length}
              </span>
            </header>
            <div className="flex flex-col gap-2">
              {grouped[status].length === 0 ? (
                <p className="rounded-md border border-dashed border-zinc-300 px-3 py-4 text-center text-xs text-zinc-400">
                  No tasks here yet
                </p>
              ) : (
                grouped[status].map((task) => (
                  <article
                    key={task.id}
                    draggable
                    onDragStart={() => setDraggingId(task.id)}
                    onDragEnd={() => setDraggingId(null)}
                    className={cn(
                      "cursor-grab rounded-md border border-zinc-200 bg-white p-3 shadow-sm active:cursor-grabbing",
                      draggingId === task.id && "opacity-50",
                    )}
                  >
                    <Link
                      href={`/projects/${projectId}/tasks/${task.id}`}
                      className="text-sm font-medium leading-snug hover:underline"
                    >
                      {task.title}
                    </Link>
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <Badge color={PRIORITY_COLOR[task.priority]}>{task.priority}</Badge>
                      {task.is_overdue ? <Badge color="red">Overdue</Badge> : null}
                      {task.assignee_username ? (
                        <span className="text-xs text-zinc-500">@{task.assignee_username}</span>
                      ) : (
                        <span className="text-xs text-zinc-400">Unassigned</span>
                      )}
                    </div>
                    <div className="mt-2 flex items-center justify-between text-xs text-zinc-500">
                      <span>
                        {task.estimated_hours ?? "—"}h est · {task.actual_hours}h actual
                      </span>
                      <span>
                        {task.subtask_count} subtasks · {task.comment_count} comments
                      </span>
                    </div>
                    {/* Keyboard / touch alternative to dragging. */}
                    <label className="mt-2 block text-xs text-zinc-500">
                      Move to
                      <select
                        aria-label={`Move ${task.title} to`}
                        value={task.status}
                        onChange={(e) => void handleDropFromSelect(task.id, e.target.value as TaskStatus)}
                        className="ml-2 rounded border border-zinc-300 bg-white px-1 py-0.5 text-xs"
                      >
                        {TASK_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {TASK_STATUS_LABELS[s]}
                          </option>
                        ))}
                      </select>
                    </label>
                  </article>
                ))
              )}
            </div>
          </section>
        ))}
      </div>
    </div>
  );

  async function handleDropFromSelect(taskId: number, status: TaskStatus) {
    const task = localTasks.find((t) => t.id === taskId);
    if (!task || task.status === status) return;
    setLocalTasks((prev) => moveTask(prev, taskId, status));
    setError(null);
    try {
      await onStatusChange(taskId, status);
    } catch {
      setError("Could not move that task. The board was reloaded.");
      setLocalTasks(tasks);
    }
  }
}
