// Phase 3 — typed wrappers around the Phase 2 API (docs/api.md).
// Pages call these functions instead of raw axios, so the endpoint paths
// and the paginated response shape live in one place. `fetchAll` follows
// DRF pagination (next links) so lists are complete, not just page 1.
import { api } from "./api";
import type { AxiosResponse } from "axios";
import type {
  Comment,
  ContributionResponse,
  GitHubEvent,
  GitHubLink,
  GitHubRepository,
  Milestone,
  NotificationItem,
  Organization,
  OrganizationMember,
  Paginated,
  Project,
  ProjectMember,
  ProjectProgress,
  RecommendResponse,
  ReportItem,
  Requirement,
  RiskAssessment,
  Sprint,
  SprintPlan,
  SprintReport,
  SubTask,
  Task,
  TaskDependency,
  TaskStatus,
  TimeEntry,
  TraceabilityResponse,
  WorkloadRecommendation,
  WorkloadRow,
} from "./types";

// DRF returns {count, next, previous, results}; walk `next` until done.
async function fetchAll<T>(path: string): Promise<T[]> {
  const items: T[] = [];
  let url: string | null = path;
  while (url) {
    const res: AxiosResponse<Paginated<T>> = await api.get<Paginated<T>>(url);
    items.push(...res.data.results);
    // `next` is an absolute URL; axios accepts it as-is.
    url = res.data.next;
  }
  return items;
}

export const organizationsApi = {
  list: () => fetchAll<Organization>("/organizations/"),
  members: (orgId: number) =>
    fetchAll<OrganizationMember>(`/organizations/${orgId}/members/`),
  create: async (data: { name: string }): Promise<Organization> => {
    const res = await api.post<Organization>("/organizations/", data);
    return res.data;
  },
};

export const projectsApi = {
  list: () => fetchAll<Project>("/projects/"),
  get: (id: number) => api.get<Project>(`/projects/${id}/`).then((r) => r.data),
  create: (data: {
    organization: number;
    name: string;
    description?: string;
    status?: string;
    start_date?: string | null;
    end_date?: string | null;
  }) => api.post<Project>("/projects/", data).then((r) => r.data),
  progress: (id: number) =>
    api.get<ProjectProgress>(`/projects/${id}/progress/`).then((r) => r.data),
  members: (id: number) => fetchAll<ProjectMember>(`/projects/${id}/members/`),
  milestones: (id: number) => fetchAll<Milestone>(`/projects/${id}/milestones/`),
};

export const tasksApi = {
  list: (projectId: number) => fetchAll<Task>(`/projects/${projectId}/tasks/`),
  get: (id: number) => api.get<Task>(`/tasks/${id}/`).then((r) => r.data),
  create: (projectId: number, data: {
    title: string;
    description?: string;
    priority?: string;
    assignee?: number | null;
    estimated_hours?: number | null;
    due_date?: string | null;
  }) => api.post<Task>(`/projects/${projectId}/tasks/`, data).then((r) => r.data),
  update: (id: number, data: Partial<Task>) =>
    api.patch<Task>(`/tasks/${id}/`, data).then((r) => r.data),
  // Phase 3 — Kanban moves go through this dedicated endpoint, not a
  // generic PATCH, so the backend can audit the move and set completed_at.
  changeStatus: (id: number, status: TaskStatus) =>
    api.patch<Task>(`/tasks/${id}/status/`, { status }).then((r) => r.data),
  subtasks: (id: number) => fetchAll<SubTask>(`/tasks/${id}/subtasks/`),
  addSubtask: (id: number, data: { title: string }) =>
    api.post<SubTask>(`/tasks/${id}/subtasks/`, data).then((r) => r.data),
  dependencies: (id: number) => fetchAll<TaskDependency>(`/tasks/${id}/dependencies/`),
  comments: (id: number) => fetchAll<Comment>(`/tasks/${id}/comments/`),
  addComment: (id: number, body: string) =>
    api.post<Comment>(`/tasks/${id}/comments/`, { body }).then((r) => r.data),
  timeEntries: (id: number) => fetchAll<TimeEntry>(`/tasks/${id}/time/`),
  addTimeEntry: (id: number, data: { hours: number; date: string; note?: string }) =>
    api.post<TimeEntry>(`/tasks/${id}/time/`, data).then((r) => r.data),
};

// Phase 4 — requirements + traceability (backend/apps/requirements).
export const requirementsApi = {
  list: (projectId: number) => fetchAll<Requirement>(`/projects/${projectId}/requirements/`),
  create: (projectId: number, data: {
    title: string;
    description?: string;
    type?: string;
    priority?: string;
    status?: string;
    source?: string;
  }) => api.post<Requirement>(`/projects/${projectId}/requirements/`, data).then((r) => r.data),
  update: (projectId: number, id: number, data: Partial<Requirement>) =>
    api.patch<Requirement>(`/projects/${projectId}/requirements/${id}/`, data).then((r) => r.data),
  linkTask: (projectId: number, id: number, taskId: number) =>
    api.post(`/projects/${projectId}/requirements/${id}/link-task/`, { task_id: taskId }).then((r) => r.data),
  unlinkTask: (projectId: number, id: number, taskId: number) =>
    api.post(`/projects/${projectId}/requirements/${id}/unlink-task/`, { task_id: taskId }).then((r) => r.data),
  traceability: (projectId: number) =>
    api.get<TraceabilityResponse>(`/projects/${projectId}/traceability/`).then((r) => r.data),
};

// Phase 4 — risk analysis. The backend computes the score (rule-based);
// these wrappers only fetch it and trigger a re-analysis.
export const riskApi = {
  analyze: (projectId: number) =>
    api.post<RiskAssessment>(`/projects/${projectId}/risk/analyze/`, {}).then((r) => r.data),
  latest: (projectId: number) =>
    api.get<RiskAssessment | { assessment: null }>(`/projects/${projectId}/risk/latest/`).then((r) => r.data),
  history: (projectId: number) =>
    api.get<{ count: number; results: RiskAssessment[] }>(`/projects/${projectId}/risk/history/`).then((r) => r.data),
};

// Phase 4 — workload. Recommendations are manager-approved: approve is
// the only call that creates an assignment (backend enforces this).
export const workloadApi = {
  summary: (projectId: number) =>
    api.get<{ results: WorkloadRow[] }>(`/projects/${projectId}/workload/`).then((r) => r.data.results),
  recommend: (projectId: number, data: {
    task_id?: number;
    title?: string;
    estimated_hours?: number;
    required_skills?: string[];
  }) => api.post<RecommendResponse>(`/projects/${projectId}/workload/recommend/`, data).then((r) => r.data),
  listRecommendations: (projectId: number) =>
    fetchAll<WorkloadRecommendation>(`/workload-recommendations/?project=${projectId}`),
  approve: (id: number) =>
    api.post<WorkloadRecommendation>(`/workload-recommendations/${id}/approve/`, {}).then((r) => r.data),
  reject: (id: number, reason?: string) =>
    api.post<WorkloadRecommendation>(`/workload-recommendations/${id}/reject/`, { reason }).then((r) => r.data),
};

// Phase 5 — sprints + AI sprint planning (backend/apps/sprints).
// plan-ai returns a DRAFT; only approve() creates the sprint.
export const sprintsApi = {
  list: (projectId: number) => fetchAll<Sprint>(`/projects/${projectId}/sprints/`),
  get: (id: number) => api.get<Sprint>(`/sprints/${id}/`).then((r) => r.data),
  create: (projectId: number, data: {
    name: string;
    goal?: string;
    start_date?: string | null;
    end_date?: string | null;
    status?: string;
  }) => api.post<Sprint>(`/projects/${projectId}/sprints/`, data).then((r) => r.data),
  update: (id: number, data: Partial<Sprint>) =>
    api.patch<Sprint>(`/sprints/${id}/`, data).then((r) => r.data),
  report: (id: number) =>
    api.get<SprintReport>(`/sprints/${id}/report/`).then((r) => r.data),
  addTask: (id: number, taskId: number) =>
    api.post(`/sprints/${id}/tasks/`, { task_id: taskId }).then((r) => r.data),
  removeTask: (id: number, taskId: number) =>
    api.delete(`/sprints/${id}/tasks/${taskId}/`).then((r) => r.data),
  planAi: (projectId: number, data: { duration_days: number; goals?: string }) =>
    api.post<SprintPlan>(`/projects/${projectId}/sprints/plan-ai/`, data).then((r) => r.data),
  listPlans: (projectId: number) =>
    fetchAll<SprintPlan>(`/projects/${projectId}/sprints/plan-ai/`),
  approvePlan: (id: number, name?: string) =>
    api.post<SprintPlan>(`/sprint-plans/${id}/approve/`, name ? { name } : {}).then((r) => r.data),
  rejectPlan: (id: number) =>
    api.post<SprintPlan>(`/sprint-plans/${id}/reject/`, {}).then((r) => r.data),
};

// Phase 5 — GitHub integration (backend/apps/github_integration).
// The token is sent once at connect and never comes back in any
// response; the UI therefore never displays it.
export const githubApi = {
  repos: (projectId: number) => fetchAll<GitHubRepository>(`/projects/${projectId}/github/repos/`),
  connect: (projectId: number, data: { repo_full_name: string; token?: string }) =>
    api.post<GitHubRepository>(`/projects/${projectId}/github/connect/`, data).then((r) => r.data),
  disconnect: (projectId: number, repoId: number) =>
    api.delete(`/projects/${projectId}/github/repos/${repoId}/`),
  activity: (projectId: number) =>
    api.get<{ connected: boolean; results: GitHubEvent[] }>(`/projects/${projectId}/github/activity/`).then((r) => r.data),
  sync: (projectId: number, repoId: number) =>
    api.post<{ connected: boolean; new_events: number; total_events: number }>(
      `/projects/${projectId}/github/repos/${repoId}/sync/`, {},
    ).then((r) => r.data),
  taskLinks: (taskId: number) => fetchAll<GitHubLink>(`/tasks/${taskId}/github-links/`),
  linkTask: (taskId: number, data: { url?: string; kind?: string; number?: number }) =>
    api.post<GitHubLink>(`/tasks/${taskId}/github-links/`, data).then((r) => r.data),
  unlinkTask: (taskId: number, linkId: number) =>
    api.delete(`/tasks/${taskId}/github-links/${linkId}/`),
};

// Phase 5 — contribution analytics (backend/apps/analytics).
// Indicators only — the backend returns no productivity score.
export const analyticsApi = {
  contributions: (projectId: number, params?: { developer?: number; from?: string; to?: string }) =>
    api.get<ContributionResponse>(`/projects/${projectId}/analytics/contributions/`, { params }).then((r) => r.data),
};

// Phase 5 — PDF reports (backend/apps/reports). Generation is
// synchronous on the server (documented in docs/api.md); the download
// is fetched as a blob so the browser saves it as a file.
export const reportsApi = {
  list: (projectId: number) => fetchAll<ReportItem>(`/projects/${projectId}/reports/`),
  generate: (projectId: number) =>
    api.post<ReportItem>(`/projects/${projectId}/reports/`, {}).then((r) => r.data),
  // The download needs the JWT, so a plain <a href> would fail auth.
  // Fetch the PDF as a blob through the authenticated client instead.
  download: async (id: number): Promise<Blob> => {
    const res = await api.get<Blob>(`/reports/${id}/`, { responseType: "blob" });
    return res.data;
  },
};

// Phase 5 — notifications (backend/apps/notifications).
export const notificationsApi = {
  list: (params?: { is_read?: boolean }) =>
    api.get<Paginated<NotificationItem>>("/notifications/", { params }).then((r) => r.data),
  unreadCount: () =>
    notificationsApi.list({ is_read: false }).then((page) => page.count),
  markRead: (id: number) =>
    api.post<NotificationItem>(`/notifications/${id}/read/`, {}).then((r) => r.data),
  markAllRead: () =>
    api.post<{ marked_read: number }>("/notifications/read-all/", {}).then((r) => r.data),
};
