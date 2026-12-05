// Phase 3 — Kanban helpers (pure functions, so they are unit-tested).
// The board itself lives in components/kanban-board.tsx; these helpers
// hold the logic that can be tested without rendering anything.
import { TASK_STATUSES, type Task, type TaskStatus } from "./types";

// Group the project's tasks into the six columns, in column order.
export function groupTasksByStatus(tasks: Task[]): Record<TaskStatus, Task[]> {
  const grouped = Object.fromEntries(
    TASK_STATUSES.map((s) => [s, [] as Task[]]),
  ) as Record<TaskStatus, Task[]>;
  for (const task of tasks) {
    // A task with an unknown status (e.g. from a future backend version)
    // falls back to Backlog instead of disappearing from the board.
    const status = (TASK_STATUSES as readonly string[]).includes(task.status)
      ? task.status
      : "backlog";
    grouped[status].push(task);
  }
  return grouped;
}

// The optimistic update applied when a card is dropped in a new column:
// the task moves immediately, and the API call (PATCH /tasks/{id}/status/)
// confirms it. If that call fails, the board reloads from the server,
// which puts the card back — the server is always the source of truth.
export function moveTask(tasks: Task[], taskId: number, status: TaskStatus): Task[] {
  return tasks.map((t) => (t.id === taskId ? { ...t, status } : t));
}
