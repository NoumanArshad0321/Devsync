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

// Phase 4 — requirement + traceability types.
// These mirror the Phase 4 backend serializers
// (backend/apps/requirements/serializers.py).
export type RequirementType = "functional" | "non_functional";
export type RequirementStatus =
  | "draft"
  | "approved"
  | "implemented"
  | "verified"
  | "deferred";

export interface LinkedTask {
  id: number;
  title: string;
  status: TaskStatus;
  priority: TaskPriority;
}

export interface Requirement {
  id: number;
  project: number;
  req_id: string;
  title: string;
  description: string;
  type: RequirementType;
  priority: TaskPriority;
  status: RequirementStatus;
  source: string;
  created_by: number | null;
  created_by_username: string | null;
  version: number;
  linked_tasks: LinkedTask[];
  task_count: number;
  is_orphan: boolean;
  is_implemented: boolean;
  created_at: string;
  updated_at: string;
}

export interface TraceabilitySummary {
  total_requirements: number;
  implemented_requirements: number;
  pending_requirements: number;
  requirements_without_tasks: number;
  orphan_req_ids: string[];
  completion_percent: number;
}

export interface TraceabilityRow {
  id: number;
  req_id: string;
  title: string;
  type: RequirementType;
  priority: TaskPriority;
  status: RequirementStatus;
  version: number;
  is_implemented: boolean;
  is_orphan: boolean;
  linked_tasks: { id: number; title: string; status: TaskStatus }[];
}

export interface TraceabilityResponse {
  project: number;
  summary: TraceabilitySummary;
  matrix: TraceabilityRow[];
}

// Phase 4 — risk analysis types. The score is computed by the backend
// (rule-based, see docs/risk-engine.md); the frontend only displays it.
export type RiskCategory = "low" | "medium" | "high";

export interface RiskFactor {
  id: number;
  factor_key: string;
  factor_name: string;
  value: string;
  ratio: number;
  contribution_points: number;
  explanation: string;
}

export interface RiskAssessment {
  id: number;
  project: number;
  score: number;
  category: RiskCategory;
  computed_by: number | null;
  computed_by_username: string | null;
  factors: RiskFactor[];
  problems: string[];
  recommended_actions: string[];
  snapshot_json: Record<string, unknown>;
  created_at: string;
}

// Phase 4 — workload types.
export interface WorkloadRow {
  user_id: number;
  username: string;
  role: string;
  skills: string[];
  capacity_hours: number;
  open_task_count: number;
  assigned_hours: number;
  available_hours: number;
  utilisation: number;
  completed_count: number;
  on_time_count: number;
}

export interface WorkloadRecommendation {
  id: number;
  project: number;
  task: number | null;
  task_title: string | null;
  recommended_user: number;
  recommended_username: string;
  status: "pending" | "approved" | "rejected";
  reason_json: {
    suitability?: number;
    skill_match?: number;
    available_capacity?: number;
    on_time_rate?: number;
    load_balance?: number;
    open_task_count?: number;
    assigned_hours?: number;
    available_hours?: number;
    matched_skills?: string[];
    explanation?: string;
    rejection_reason?: string;
    [key: string]: unknown;
  };
  requested_by: number | null;
  requested_by_username: string | null;
  decided_by: number | null;
  decided_by_username: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface RecommendResponse {
  project: number;
  task: number | null;
  task_title: string;
  estimated_hours: number;
  required_skills: string[];
  recommendations: WorkloadRecommendation[];
  excluded: { user_id: number; username: string; reason: string }[];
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

// Phase 5 — sprints, AI sprint planning, GitHub, analytics, reports,
// notifications (backend/apps/sprints, github_integration, analytics,
// reports, notifications).
export type SprintStatus = "planned" | "active" | "completed" | "cancelled";

export interface SprintTaskItem {
  task: number;
  task_title: string;
  task_status: TaskStatus;
  assignee_username: string | null;
}

export interface Sprint {
  id: number;
  project: number;
  name: string;
  goal: string;
  start_date: string | null;
  end_date: string | null;
  status: SprintStatus;
  created_by: number | null;
  created_at: string;
  updated_at: string;
  tasks: SprintTaskItem[];
  task_count: number;
  completed_task_count: number;
}

export interface SprintReport {
  sprint: number;
  name: string;
  status: SprintStatus;
  start_date: string | null;
  end_date: string | null;
  total_tasks: number;
  completed_tasks: number;
  pending_tasks: number;
  progress_percent: number;
  completed: SprintTaskItem[];
  pending: SprintTaskItem[];
}

export type PlanSource = "ai" | "rule";

export interface PlanAssignment {
  task_id: number;
  task_title?: string;
  developer_id: number;
  developer_username?: string;
  estimated_hours: number;
}

export interface DroppedPlanItem {
  task_id?: number;
  developer_id?: number;
  estimated_hours?: number;
  reason: string;
}

export interface SprintPlan {
  id: number;
  project: number;
  goals: string;
  duration_days: number;
  source: PlanSource;
  status: "draft" | "approved" | "rejected";
  plan_json: {
    objectives: string[];
    assignments: PlanAssignment[];
    blockers: string[];
    dropped: DroppedPlanItem[];
  };
  sprint: number | null;
  created_by: number | null;
  created_at: string;
  decided_at: string | null;
}

export interface GitHubRepository {
  id: number;
  project: number;
  repo_full_name: string;
  repo_url: string;
  default_branch: string;
  connected_by: number | null;
  connected_by_username: string | null;
  created_at: string;
  updated_at: string;
  last_synced_at: string | null;
  // The token is NEVER in any API response — there is no token field here.
  webhook_secret?: string; // returned once, at connect time only
}

export interface GitHubEvent {
  id: number;
  repository: number;
  event_type: string;
  external_id: string;
  title: string;
  url: string;
  actor: string;
  linked_task: number | null;
  created_at: string;
  occurred_at: string | null;
}

export interface GitHubLink {
  id: number;
  task: number;
  kind: "issue" | "pr";
  number: number;
  url: string;
  title: string;
  state: string;
  created_by: number | null;
  created_at: string;
}

export interface ContributionRow {
  user_id: number;
  username: string;
  tasks_completed: number;
  tasks_pending: number;
  tasks_delayed: number;
  prs_linked: number;
  prs_merged: number;
  issues_linked: number;
  issues_closed: number;
  estimated_hours: number;
  actual_hours: number;
  sprints_participated: number;
}

export interface ContributionResponse {
  project: number;
  developer: number | null;
  from: string | null;
  to: string | null;
  // The backend's own framing, shown verbatim in the UI: these are
  // indicators, not a productivity score.
  note: string;
  results: ContributionRow[];
}

export interface ReportItem {
  id: number;
  project: number;
  risk_assessment: number | null;
  file: string | null;
  created_by: number | null;
  created_by_username: string | null;
  created_at: string;
}

export type NotificationType =
  | "task_assigned"
  | "deadline_reminder"
  | "overdue"
  | "project_invitation"
  | "comment_mention"
  | "sprint_started"
  | "sprint_completed"
  | "high_risk";

export interface NotificationItem {
  id: number;
  type: NotificationType;
  title: string;
  message: string;
  project: number | null;
  project_name: string | null;
  task: number | null;
  task_title: string | null;
  is_read: boolean;
  email_sent: boolean;
  created_at: string;
}
