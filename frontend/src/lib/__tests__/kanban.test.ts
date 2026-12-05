// Phase 3 — tests for the Kanban helpers (lib/kanban.ts).
// These are pure functions, so they are tested without rendering anything.
import { describe, expect, it } from "vitest";
import { groupTasksByStatus, moveTask } from "@/lib/kanban";
import type { Task } from "@/lib/types";

function makeTask(id: number, status: Task["status"]): Task {
  return {
    id,
    project: 1,
    title: `Task ${id}`,
    description: "",
    status,
    priority: "medium",
    assignee: null,
    assignee_username: null,
    reporter: null,
    reporter_username: null,
    estimated_hours: null,
    actual_hours: 0,
    due_date: null,
    is_overdue: false,
    subtask_count: 0,
    comment_count: 0,
    created_at: "",
    updated_at: "",
    completed_at: null,
  };
}

describe("groupTasksByStatus", () => {
  it("puts every task in its own column and leaves empty columns empty", () => {
    const grouped = groupTasksByStatus([
      makeTask(1, "backlog"),
      makeTask(2, "todo"),
      makeTask(3, "todo"),
      makeTask(4, "completed"),
    ]);
    expect(grouped.backlog).toHaveLength(1);
    expect(grouped.todo).toHaveLength(2);
    expect(grouped.completed).toHaveLength(1);
    expect(grouped.blocked).toHaveLength(0);
    expect(grouped.in_progress).toHaveLength(0);
  });

  it("sends a task with an unknown status to Backlog instead of dropping it", () => {
    const weird = makeTask(9, "something_new" as Task["status"]);
    expect(groupTasksByStatus([weird]).backlog).toHaveLength(1);
  });
});

describe("moveTask", () => {
  it("moves only the dragged task to the new status", () => {
    const tasks = [makeTask(1, "todo"), makeTask(2, "todo")];
    const moved = moveTask(tasks, 1, "in_progress");
    expect(moved.find((t) => t.id === 1)?.status).toBe("in_progress");
    expect(moved.find((t) => t.id === 2)?.status).toBe("todo");
    // The original list is untouched (pure function, no mutation).
    expect(tasks[0].status).toBe("todo");
  });
});
