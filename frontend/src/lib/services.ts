// Phase 3 — typed wrappers around the Phase 2 API (docs/api.md).
// Pages call these functions instead of raw axios, so the endpoint paths
// and the paginated response shape live in one place. `fetchAll` follows
// DRF pagination (next links) so lists are complete, not just page 1.
import { api } from "./api";
import type { AxiosResponse } from "axios";
import type {
  Comment,
  Milestone,
  Organization,
  OrganizationMember,
  Paginated,
  Project,
  ProjectMember,
  ProjectProgress,
  RecommendResponse,
  Requirement,
  RiskAssessment,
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
