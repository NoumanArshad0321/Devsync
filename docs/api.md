# DevSync 2.0 — API Documentation (Phase 2)

Base URL: `/api/v1/`. All endpoints require authentication unless
marked otherwise, via `Authorization: Bearer <access_token>`.

Lists are paginated (`page`, `page_size` up to 100) and return:

```json
{"count": 3, "next": null, "previous": null, "results": [...]}
```

Every error returns the same shape:

```json
{"error": {"code": "not_found", "message": "...", "details": {}}}
```

## Auth

| Method & path | Who | Description |
|---|---|---|
| `POST /auth/register/` | Anyone | Create a user. Returns `user`, `access`, `refresh`. Password min. 8 chars. |
| `POST /auth/login/` | Anyone | `{"username", "password"}` → `access`, `refresh`, `user`. |
| `POST /auth/refresh/` | Anyone | `{"refresh"}` → new `access` (rotation on). |
| `POST /auth/logout/` | Anyone with a refresh token | Blacklists the refresh token. Returns 204. |
| `GET /auth/me/` | Authenticated | Current user + profile (skills, capacity). |
| `PATCH /auth/me/` | Authenticated | Update name and/or `{"profile": {...}}`. |

## Organisations

| Method & path | Who | Description |
|---|---|---|
| `GET /organizations/` | Member | Only organisations the user belongs to. |
| `POST /organizations/` | Any user | Creates the org; the creator becomes its admin. |
| `GET /organizations/{id}/` | Member | Non-members get 404. |
| `PATCH/DELETE /organizations/{id}/` | Org admin | |
| `GET /organizations/{id}/members/` | Member | Membership list with roles. |
| `POST /organizations/{id}/invite/` | Admin / manager | `{"email" \| "username", "role"}` — the invited user must already exist (Phase 2). |

## Projects

| Method & path | Who | Description |
|---|---|---|
| `GET /projects/` | Member | Projects the user belongs to (or admins). Filter `?status=`, `?organization=`. |
| `POST /projects/` | Org admin / manager | `{"organization", "name", ...}`. Creator becomes project manager. |
| `GET /projects/{id}/` | Member | Includes `progress_percent` and `member_count`. |
| `PATCH/DELETE /projects/{id}/` | Project manager | |
| `GET /projects/{id}/progress/` | Member | `total/completed/pending/overdue/blocked_tasks`, `progress_percent`. |
| `GET/POST /projects/{id}/members/` | Member / manager to add | New member must already be in the organisation. |
| `PATCH/DELETE /projects/{id}/members/{mid}/` | Project manager | |
| `GET/POST /projects/{id}/milestones/` | Member / manager to add | |
| `PATCH/DELETE /projects/{id}/milestones/{mid}/` | Project manager | |

## Tasks

| Method & path | Who | Description |
|---|---|---|
| `GET /projects/{id}/tasks/` | Member | Filter `?status=`, `?priority=`, `?assignee=`; search `?search=`; order `?ordering=due_date`. |
| `POST /projects/{id}/tasks/` | Project manager | Assignee must be a project member. `reporter` is set automatically. |
| `GET /tasks/{id}/` | Member | |
| `PATCH /tasks/{id}/` | Manager: any field. Assignee: `status` only. Others: 403. | |
| `DELETE /tasks/{id}/` | Project manager | |
| `PATCH /tasks/{id}/status/` | Manager or assignee | Kanban move: `{"status": "in_progress"}`. Sets `completed_at` automatically. |

`actual_hours` is read-only: it is the sum of the task's time entries.

## Subtasks, dependencies, comments, time

All nested under `/tasks/{task_id}/...`, all visible to project members.

| Path | Create rule |
|---|---|
| `.../subtasks/` | Manager or the task's assignee. |
| `.../dependencies/` | Manager only. `{"depends_on_task", "type"}`. Same-project only; cycles are rejected with 400. |
| `.../comments/` | Any project member. `{"body", "mentions": [user_ids]}`. |
| `.../time/` | Assignee or manager. `{"hours", "date", "note"}`. Hours must be > 0 and ≤ 24. Saving/deleting an entry recomputes the task's `actual_hours`. |

## Activity log (read-only)

| Method & path | Who | Description |
|---|---|---|
| `GET /activity/` | Member | Activity for the user's projects. Filter `?project=`, `?action=`, `?object_type=`. |
| `POST /activity/` | — | Not allowed (405). The log is append-only. |

Logged actions include `project.created`, `task.created`,
`task.status_changed`, `task.comment_added`, `organization.member_invited`,
`project.member_added/removed`, `milestone.created`.

## Requirements (Phase 4)

| Method & path | Who | Description |
|---|---|---|
| `GET/POST /projects/{id}/requirements/` | Member / manager to add | Requirements get auto IDs `REQ-001`, `REQ-002`, … per project. |
| `GET/PATCH/DELETE /projects/{id}/requirements/{rid}/` | Member / manager to change | Every update bumps `version` by 1 and is logged. |
| `POST /projects/{id}/requirements/{rid}/link-task/` | Project manager | `{"task_id": 12}` — same project only; duplicates rejected. |
| `POST /projects/{id}/requirements/{rid}/unlink-task/` | Project manager | `{"task_id": 12}`. |
| `GET /projects/{id}/traceability/` | Member | The matrix + summary: total, implemented, pending, requirements without tasks (orphan IDs listed), completion %. |

## Risk analysis (Phase 4 — rule-based, explainable)

| Method & path | Who | Description |
|---|---|---|
| `POST /projects/{id}/risk/analyze/` | Member | Computes the score from real rows and stores the assessment + one factor row per factor. Returns score, category, factors, problems, recommended actions. |
| `GET /projects/{id}/risk/latest/` | Member | Newest assessment, or `{"assessment": null}` if none yet. |
| `GET /projects/{id}/risk/history/` | Member | Every assessment, newest first. Weights in old snapshots never change. |
| `GET/PATCH /organizations/{id}/risk-configuration/` | Member / admin or manager to change | Weights (must sum to 100) and Low/Medium thresholds. See `docs/risk-engine.md` for the formula. |

## Workload (Phase 4 — recommends, never assigns)

| Method & path | Who | Description |
|---|---|---|
| `GET /projects/{id}/workload/` | Member | Per-member workload: open tasks, assigned hours, capacity, free hours, completed / on-time counts. |
| `POST /projects/{id}/workload/recommend/` | Project manager | `{"task_id": 12}` or `{"title", "estimated_hours", "required_skills": [...]}`. Returns the top 3 candidates (each stored as a pending recommendation) plus `excluded` developers who cannot fit the task. |
| `GET /workload-recommendations/?project={id}` | Member | List recommendations for a project. |
| `POST /workload-recommendations/{id}/approve/` | Project manager | Approves and — only now — assigns the task to the recommended developer. |
| `POST /workload-recommendations/{id}/reject/` | Project manager | `{"reason": "..."}` — rejection and reason are stored. |

## Not in Phase 2

Requirements, sprints, risk/workload intelligence, GitHub, AI sprint
planning, reports and notifications arrive in Phases 4–5. Their
endpoints are specified in `IMPLEMENTATION_PLAN.md` §5.3.

> Phase 4 (done): requirements + traceability, risk and workload are
> documented above. Still to come (Phase 5): sprints, GitHub, AI sprint
> planning, reports, notifications.
