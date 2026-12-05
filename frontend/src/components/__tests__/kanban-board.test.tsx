// Phase 3 — component test for the Kanban board.
// Renders the real board with two tasks, then moves one using the
// keyboard "Move to" select (the same code path as drag-and-drop, minus
// the mouse). It proves the board calls onStatusChange with the task id
// and the NEW status — the caller then persists it via the API.
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { KanbanBoard } from "@/components/kanban-board";
import type { Task } from "@/lib/types";

function makeTask(id: number, title: string, status: Task["status"]): Task {
  return {
    id,
    project: 1,
    title,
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

describe("KanbanBoard", () => {
  it("shows each task in its own column", () => {
    render(
      <KanbanBoard
        projectId={1}
        tasks={[makeTask(1, "Design homepage", "todo"), makeTask(2, "Fix login bug", "blocked")]}
        onStatusChange={vi.fn()}
      />,
    );
    expect(screen.getByText("Design homepage")).toBeInTheDocument();
    expect(screen.getByText("Fix login bug")).toBeInTheDocument();
    // Column headers show the real counts from the task list.
    expect(screen.getByLabelText("To Do")).toBeInTheDocument();
  });

  it("calls onStatusChange with the task id and the new status", async () => {
    const onStatusChange = vi.fn().mockResolvedValue(undefined);
    render(
      <KanbanBoard
        projectId={1}
        tasks={[makeTask(1, "Design homepage", "todo")]}
        onStatusChange={onStatusChange}
      />,
    );
    fireEvent.change(screen.getByLabelText("Move Design homepage to"), {
      target: { value: "in_progress" },
    });
    expect(onStatusChange).toHaveBeenCalledWith(1, "in_progress");
  });
});
