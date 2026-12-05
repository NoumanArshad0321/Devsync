// Phase 3 — API types.
// These mirror the Django REST Framework serializers from Phase 2
// (see backend/apps/*/serializers.py and docs/api.md).
// If the backend changes a field, change it here too — the frontend
// never invents fields the API does not return.

export interface User {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  date_joined: string;
}

export interface UserProfile {
  id: number;
  user: User;
  skills: string[];
  capacity_hours_per_week: number;
  bio: string;
}

export interface MeResponse {
  user: User;
  profile: UserProfile;
}

export type OrgRole = "admin" | "manager" | "developer";

export interface Organization {
  id: number;
  name: string;
  slug: string;
  created_by: number | null;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface OrganizationMember {
  id: number;
  organization: number;
  user: number;
  username: string;
  email: string;
  role: OrgRole;
  joined_at: string;
}

export type ProjectStatus = "planning" | "active" | "on_hold" | "completed" | "archived";

export interface Project {
  id: number;
  organization: number;
  name: string;
  slug: string;
  description: string;
  status: ProjectStatus;
  start_date: string | null;
  end_date: string | null;
  created_by: number | null;
  progress_percent: number;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectProgress {
  total_tasks: number;
  completed_tasks: number;
  pending_tasks: number;
  overdue_tasks: number;
  blocked_tasks: number;
  progress_percent: number;
}

export type ProjectMemberRole = "manager" | "developer";

export interface ProjectMember {
  id: number;
  project: number;
  user: number;
  username: string;
  email: string;
  role: ProjectMemberRole;
  joined_at: string;
}

export interface Milestone {
  id: number;
  project: number;
  title: string;
  description: string;
  due_date: string | null;
  status: "pending" | "in_progress" | "completed";
  created_at: string;
}

// Phase 3 — the six Kanban columns. These exact strings are the
// Task.status values in the Phase 2 backend; the board sends them
// unchanged to PATCH /tasks/{id}/status/.
export const TASK_STATUSES = [
  "backlog",
  "todo",
  "in_progress",
  "in_review",
  "completed",
  "blocked",
] as const;

export type TaskStatus = (typeof TASK_STATUSES)[number];

export const TASK_STATUS_LABELS: Record<TaskStatus, string> = {
  backlog: "Backlog",
  todo: "To Do",
  in_progress: "In Progress",
  in_review: "In Review",
  completed: "Completed",
  blocked: "Blocked",
};

export type TaskPriority = "low" | "medium" | "high" | "critical";

export interface Task {
  id: number;
  project: number;
  title: string;
  description: string;
  status: TaskStatus;
  priority: TaskPriority;
  assignee: number | null;
  assignee_username: string | null;
  reporter: number | null;
  reporter_username: string | null;
  estimated_hours: number | null;
  actual_hours: number;
  due_date: string | null;
  is_overdue: boolean;
  subtask_count: number;
  comment_count: number;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface SubTask {
  id: number;
  task: number;
  title: string;
  status: "todo" | "in_progress" | "completed";
  assignee: number | null;
  assignee_username: string | null;
  due_date: string | null;
  created_at: string;
}

export interface TaskDependency {
  id: number;
  task: number;
  depends_on_task: number;
  task_title: string;
  depends_on_title: string;
  type: "blocks" | "is_blocked_by" | "relates_to";
  created_at: string;
}

export interface Comment {
  id: number;
  task: number;
  author: number;
  author_username: string;
  body: string;
  mentions: number[];
  created_at: string;
  updated_at: string;
}

export interface TimeEntry {
  id: number;
  task: number;
  user: number;
  username: string;
  hours: number;
  date: string;
  note: string;
  created_at: string;
}

// DRF paginated list shape (see docs/api.md).
export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

// DRF error shape used by the Phase 2 backend (apps/common).
export interface ApiErrorBody {
  error: { code: string; message: string; details: Record<string, unknown> };
}
