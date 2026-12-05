// Phase 5 — pure helpers for the sprints / planning / notifications
// pages. Pure functions (no API calls) so they are unit-tested. The
// labelling matters: a rule-based plan must never be shown as AI
// output, so the label is decided here, in one place, from the
// backend's `source` field.
import type { NotificationType, PlanSource } from "./types";

// The honest label for a plan's source. "ai" means Gemini produced it
// (and the backend validated it); "rule" means the rule-based planner
// ran because Gemini was unavailable.
export function planSourceLabel(source: PlanSource): string {
  return source === "ai" ? "AI-assisted" : "Rule-based fallback";
}

export function planSourceNote(source: PlanSource): string {
  return source === "ai"
    ? "Gemini suggested this plan from your real project data. It was checked by the server before it reached you — invalid items were dropped."
    : "Gemini was unavailable (no key, quota, or timeout), so this plan was built by the rule-based planner: priority order, dependency order, greedy capacity fit. It is not AI output.";
}

// Progress as a whole percent; an empty sprint is 0%, never NaN.
export function sprintProgressPercent(completed: number, total: number): number {
  if (!total) return 0;
  return Math.round((completed / total) * 100);
}

export function notificationTypeLabel(type: NotificationType): string {
  return {
    task_assigned: "Task assigned",
    deadline_reminder: "Deadline approaching",
    overdue: "Overdue",
    project_invitation: "Project invitation",
    comment_mention: "Mentioned in a comment",
    sprint_started: "Sprint started",
    sprint_completed: "Sprint completed",
    high_risk: "High-risk alert",
  }[type];
}
