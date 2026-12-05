# DevSync 2.0 — API Documentation (Phase 5)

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

## Health check (Phase 6, public — no auth)

| Endpoint | Response |
|---|---|
| `GET /health/` | `{"status": "ok"}` — no auth, no database query. Used by Render's health check (`backend/render.yaml`). |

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

## Sprints (Phase 5)

| Method & path | Who | Description |
|---|---|---|
| `GET/POST /projects/{id}/sprints/` | Member / manager to add | Sprint: name, goal, start/end dates, status planned/active/completed/cancelled. Only one sprint may be active per project — the server returns 400 otherwise. |
| `GET/PATCH/DELETE /sprints/{id}/` | Member / manager to change | Flat detail route (also available nested under the project). |
| `POST /sprints/{id}/tasks/` | Project manager | `{"task_id": 12}` — adds a task to the sprint; duplicates rejected. |
| `DELETE /sprints/{id}/tasks/{task_id}/` | Project manager | Removes the task from the sprint. |
| `GET /sprints/{id}/report/` | Member | Completed vs pending, counts, progress %. |
| `POST /projects/{id}/sprints/plan-ai/` | Project manager | `{"duration_days": 14, "goals": "..."}` — returns a **draft** `SprintPlan` (`source` "ai" or "rule", `status` "draft"). Nothing is created yet. |
| `GET /projects/{id}/sprints/plan-ai/` | Member | List plans for the project. |
| `GET /projects/{id}/sprints/plan-ai/{pid}/` | Member | One plan. |
| `POST /sprint-plans/{id}/approve/` | Project manager | Approves the draft — **only now** is the sprint created and its tasks assigned. Optional `{"name": "Sprint 1"}`. |
| `POST /sprint-plans/{id}/reject/` | Project manager | Rejects the draft; nothing is created. |

**AI sprint planning — honest labelling.** The planner sends only real project data (pending tasks, developers with capacities, goals) to Gemini (`GEMINI_API_KEY` env var, never in chat or logs). The response is validated before it reaches anyone: every task must exist and be pending, no developer over capacity, dependencies respected where known; invalid items are dropped and listed in `plan_json.dropped` with reasons. If Gemini is unavailable (no key, quota, timeout), the rule-based planner runs instead (priority order, dependency order, greedy capacity fit) and the plan is labelled `source: "rule"` — "Rule-based fallback" in the UI — never presented as AI output.

**Risk link.** A sprint's completion feeds the risk engine's sprint-deviation factor (see `docs/risk-engine.md`): deviation = 1 − (completed / planned) for the active sprint, else the most recent one; 0 with an explanation when no sprint exists. The seed's "Website Redesign" has an active sprint (1 of 4 done, deviation 0.75); "Mobile App Launch" has none, so its hand-checked 66/100 is unchanged.

## GitHub integration (Phase 5)

| Method & path | Who | Description |
|---|---|---|
| `POST /projects/{id}/github/connect/` | Project manager | `{"repo_full_name": "acme/demo", "token": "ghp_…"}` (token optional — public repos validate without one). Validates the repo against the GitHub API, stores the token **encrypted** (Fernet, key from `GITHUB_TOKEN_KEY` env or derived from `SECRET_KEY` as a documented dev fallback), returns the `webhook_secret` **once**. No token is ever returned by any response or logged. |
| `GET /projects/{id}/github/repos/` | Member | Connected repos (no token fields). |
| `DELETE /projects/{id}/github/repos/{rid}/` | Project manager | Disconnects (deletes the stored token too). |
| `POST /projects/{id}/github/repos/{rid}/sync/` | Project manager | On-demand REST polling: fetches recent repo events into the activity timeline. Returns `{"new_events": n, "total_events": n}`. |
| `GET /projects/{id}/github/activity/` | Member | `{"connected": bool, "results": [...]}` — PR opened/merged, issue opened/closed, pushes. When nothing is connected the UI says so and explains how to connect; it never shows fake activity. |
| `POST /webhooks/github/` | GitHub | Webhook receiver. Verifies the HMAC `X-Hub-Signature-256` against the stored secret (bad signature → 400, nothing stored), ignores duplicate deliveries by `X-GitHub-Delivery` (idempotent), links `#<task-id>` in a PR/issue body to that task. |
| `GET/POST /tasks/{id}/github-links/` | Member / manager to add | Link a task to an issue/PR by URL (validated against GitHub when a token is available; otherwise the URL shape is checked and the state is recorded as "unknown"). |
| `DELETE /tasks/{id}/github-links/{lid}/` | Project manager | Removes a link. |

**No background polling yet.** Activity arrives via on-demand sync + webhooks only; Celery is not set up in this codebase. That is the honest limit, and it is also why the webhook secret matters — set the repo's webhook to `POST /api/v1/webhooks/github/` with content type `application/json`.

## Contribution analytics (Phase 5)

| Method & path | Who | Description |
|---|---|---|
| `GET /projects/{id}/analytics/contributions/?developer=&from=&to=` | Member | Per-developer indicators: tasks completed/pending/delayed, PRs linked/merged, issues linked/closed, estimated vs actual hours, sprint participation. The response carries the note "Contribution indicators, not a productivity score" — there is deliberately no single productivity % anywhere. |

## PDF reports (Phase 5)

| Method & path | Who | Description |
|---|---|---|
| `POST /projects/{id}/reports/` | Project manager | Generates the PDF **synchronously** and returns the report (`status: "ready"`). Synchronous is a documented choice: for demo-size projects generation takes well under a second; if reports ever get slow, this becomes a background job with a status endpoint (Celery is not set up yet). |
| `GET /projects/{id}/reports/` | Member | Paginated list of generated reports. |
| `GET /reports/{id}/` | Member | Downloads the PDF file. |

A report is a snapshot: overview, overall completion, completed/pending/overdue tasks, the risk score + factor breakdown (reusing the **same** `RiskAssessment` the dashboard shows — its id is printed in the PDF), a workload distribution bar chart, sprint progress, requirement traceability summary, blockers and recommended actions. Charts are drawn server-side with ReportLab graphics. A project with no data still generates a valid report (empty sections say so).

## Notifications (Phase 5)

| Method & path | Who | Description |
|---|---|---|
| `GET /notifications/?is_read=` | Signed-in user | Only the caller's own notifications, newest first. |
| `POST /notifications/{id}/read/` | Owner | Marks one as read. |
| `POST /notifications/read-all/` | Signed-in user | Marks all of the caller's as read; returns `{"marked_read": n}`. |

Triggers: task assigned, deadline approaching (management command `python manage.py check_deadlines` — tasks due within 2 days or overdue, once per task per day), overdue, project invitation, comment mention (`@user` via the comment's `mentions` list), sprint started/completed, high-risk alert (risk score crosses **into** High only). Email is best-effort: attempted only when the user has an email address and `EMAIL_HOST` is set; a failure is logged and never fails the triggering action. By default (no SMTP configured) notifications are in-app only.

## Not in Phase 2

Requirements, sprints, risk/workload intelligence, GitHub, AI sprint
planning, reports and notifications arrive in Phases 4–5. Their
endpoints are specified in `IMPLEMENTATION_PLAN.md` §5.3.

> Phase 4 (done): requirements + traceability, risk and workload are
> documented above. Phase 5 (done): sprints, AI sprint planning, GitHub,
> contribution analytics, PDF reports and notifications are documented
> above. Still to come (Phase 6): hardening + deployment.
