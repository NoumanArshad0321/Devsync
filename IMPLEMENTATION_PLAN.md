# DevSync 2.0 — Technical Implementation Plan

**Project:** DevSync 2.0 – Intelligent Software Project Management & Developer Collaboration Platform with Predictive Risk Analysis and Workload Optimization
**Author:** Nouman Arshad
**Date:** 5 December 2026
**Status:** All 6 phases done 2026-12-05 — backend, frontend, intelligence, integrations, hardening & deployment prep. See PROGRESS.md for per-phase detail; deployment status (live URLs or blockers) is in PROGRESS.md Phase 6.
**Working folder:** `workspace/DevSync/`

---

## 0. Inspection of the existing repository — what I actually found

I inspected `workspace/DevSync/` before writing this plan, as instructed.

**Result: there is no existing repository to preserve.**

- Contents: only `README.md` (75 bytes, created 5 Dec 2026 when the folder was made)
- No git repository (`fatal: not a git repository`)
- No `package.json`, `requirements.txt`, `manage.py`, `next.config.*`, database files, or any backend / frontend code
- No prior DevSync code in memory or in any other workspace folder

**Consequence:** DevSync 2.0 is a **greenfield build**. Nothing will be overwritten. The plan below starts from an empty folder, and Phase 2 will create the repository structure from scratch.

This also means there is no legacy design to work around — the architecture, naming, and database in this document are the first decisions, not revisions.

---

## 1. What DevSync 2.0 is — and what it is not

### 1.1 Objective in one paragraph

DevSync 2.0 is a central platform for small software teams and university software-engineering project teams to manage projects, requirements and tasks — and, unlike a generic task tracker, to **understand** the project: is it at risk, who is overloaded, which requirements have no work behind them, and what should the manager do next. Every intelligent claim must be traceable to real database records.

### 1.2 What makes it different from a generic CRUD app

A generic app stores tasks. DevSync 2.0 must also:

1. **Explain risk** — a score with the exact reasons behind it, not a black-box number.
2. **Recommend, not reassign** — workload suggestions that a manager approves; the system never moves work by itself.
3. **Trace requirements to work** — every requirement either has linked tasks or is visibly orphaned.
4. **Connect real development activity** — GitHub issues, PRs and commits linked to tasks, not typed-in commit counts.
5. **Plan sprints from real data** — the AI assistant reads the actual backlog, capacities and history, and its plan needs manager approval.

### 1.3 Non-goals (to keep the FYP demonstrable)

- Not a code editor, not a CI/CD runner, not a chat app.
- Not a replacement for GitHub — it reads and links GitHub activity, it does not re-implement it.
- No automatic task reassignment, no automatic sprint creation, no silent AI decisions.
- No machine-learning claim without labelled data. Risk scoring in v1 is **rule-based and explainable** (see §6). Scikit-learn is used only if a validated use case and dataset appear later — it is not forced in to look impressive.

---

## 2. Technology stack — as specified, with the decisions behind it

| Layer | Choice | Why this choice |
|---|---|---|
| Frontend | Next.js (App Router) + TypeScript | Type safety, file-based routing, good Vercel deployment, server components for dashboards |
| UI | Tailwind CSS + shadcn/ui + Lucide icons | Consistent design system, accessible components, Linear/Vercel-style minimal look |
| Charts | Recharts | React-native charts for risk, workload and sprint views |
| Forms | React Hook Form + Zod | Validation on the client that mirrors the backend, typed errors |
| HTTP | Axios (with interceptors) | Central JWT attach / refresh handling |
| Backend | Python + Django + Django REST Framework | Mature ORM, migrations, admin, permission system — ideal for a data-heavy FYP |
| Auth | JWT (Simple JWT) | Stateless API auth for a separate Next.js frontend |
| Async | Celery + Redis | Email, PDF generation, GitHub sync, risk recomputation — never block a request |
| Database | PostgreSQL | Relational integrity, the only database for production data |
| AI | Gemini API (configurable) | Sprint-planning assistant only; all other intelligence is rule-based in Python |
| ML | Scikit-learn — conditional only | Only if a suitable dataset + validated use case exists (§6.6) |
| Integrations | GitHub REST API + Webhooks | Repository activity, linked issues / PRs |
| Email | Django email backend (SMTP, configurable) | Notifications; provider chosen in §11 |
| Frontend deploy | Vercel | Native Next.js hosting |
| Backend deploy | Render (primary) / Railway (alternative) | Managed Python + Postgres; Render is the default in this plan |
| Database deploy | Managed PostgreSQL on Render/Railway | Backups and persistence; never SQLite in production |

**Local development:** PostgreSQL runs locally (or in Docker) for development; SQLite is acceptable only for a quick first boot test, never for the demo data. The frontend and backend run as two separate processes locally, exactly as they will in production — this keeps responsibilities separate (Rule 11).

**Versions to pin at Phase 2 start:** Python 3.12, Django 5.x, DRF 3.15+, Node 20 LTS, Next.js 14/15 (latest stable at build time — record the exact version in the README when scaffolding), PostgreSQL 16.

---

## 3. Users, roles and permissions

Three roles only. Permissions are enforced **on the backend** (DRF permission classes + object-level checks). Frontend hiding is presentation only and is never treated as security.

| Capability | Admin | Project Manager | Developer |
|---|---|---|---|
| Manage users / organisations | Yes | No | No |
| View all projects / system activity | Yes | Own projects only | Assigned projects only |
| Create project | No* | Yes | No |
| Invite developers to a project | No | Yes | No |
| Create / edit requirements | No | Yes | No (read) |
| Create / assign tasks, manage sprints | No | Yes | No |
| Update own task status, hours, comments | No | Own tasks | Yes |
| Link GitHub activity to own tasks | No | Yes | Yes |
| View analytics / reports / AI recommendations | Yes (all) | Yes (own projects) | Own workload + own contributions only |
| Approve AI sprint plan / workload recommendation | No | Yes | No |
| Manage platform settings | Yes | No | No |

\* An Admin who also manages a project is given the Project Manager role on that project — roles are per-organisation / per-project membership, not a single global flag. A user can be a Manager on one project and a Developer on another.

**Permission model in code:** `OrganizationMembership` (role: admin / manager / developer) + `ProjectMember` (role on that project). Every API view checks: (1) authenticated, (2) member of the organisation, (3) member of the project (where applicable), (4) role allows the action. Tests in Phase 6 must prove a Developer cannot create a project or read another project's data by calling the API directly, even if the UI hides the button.

---

## 4. System architecture

```
                    ┌─────────────────────────┐
                    │   Next.js frontend      │
                    │   (Vercel)              │
                    │   TypeScript / Tailwind │
                    │   shadcn/ui / Recharts  │
                    └────────────┬────────────┘
                                 │ HTTPS / JSON (Axios, JWT)
                    ┌────────────▼────────────┐
                    │   Django REST API       │
                    │   (Render / Railway)    │
                    │   DRF · JWT · RBAC      │
                    │   Risk engine · Workload│
                    │   engine · PDF reports  │
                    └────┬─────────┬──────────┘
                         │         │ Celery tasks
              ┌──────────▼──┐  ┌───▼────────┐
              │ PostgreSQL  │  │ Redis +    │
              │ (managed)   │  │ Celery     │
              └─────────────┘  │ workers    │
                               └─────┬──────┘
                                     │ webhooks / API
                               ┌─────▼──────┐
                               │ GitHub API │
                               │ Gemini API │
                               │ SMTP email │
                               └────────────┘
```

**Key architectural decisions**

1. **Separate frontend and backend repositories / folders, one API contract.** The frontend never touches the database. All data goes through DRF endpoints documented in §5.3.
2. **Risk and workload are backend services, not frontend calculations.** The frontend displays a score and its explanation; it never computes it. This guarantees the dashboard, the PDF report and the API all agree.
3. **Async for slow work.** PDF generation, GitHub sync, email, and risk recomputation run in Celery. A request that triggers them returns immediately with a job status.
4. **GitHub tokens are never sent to the frontend.** They are stored encrypted server-side (see §8.4) and used only by backend workers.
5. **Every write is an ActivityLog row.** Who did what, when, to which object — this feeds the timeline, the audit view, and the contribution analytics.

### Repository layout (to be created in Phase 2)

```
DevSync/
├── README.md                    # setup, stack, how to run, demo accounts
├── IMPLEMENTATION_PLAN.md       # this document
├── PROGRESS.md                  # phase-by-phase progress log (Rule 13)
├── docs/
│   ├── api.md                   # API documentation (generated + hand-written)
│   ├── database.md              # ER diagram + table notes
│   ├── risk-engine.md           # formula, weights, worked examples
│   └── deployment.md            # Vercel + Render steps, env vars
├── backend/                     # Django project
│   ├── config/                  # settings, urls, celery, wsgi
│   ├── apps/
│   │   ├── accounts/            # users, organisations, memberships, JWT
│   │   ├── projects/            # projects, members, milestones
│   │   ├── requirements/        # requirements + traceability
│   │   ├── tasks/               # tasks, subtasks, dependencies, comments, time
│   │   ├── sprints/             # sprints + sprint tasks
│   │   ├── intelligence/        # risk engine, workload engine, recommendations
│   │   ├── github_integration/  # repos, events, webhooks
│   │   ├── analytics/           # contribution aggregates (read models)
│   │   ├── reports/             # PDF generation
│   │   └── notifications/       # in-app + email notifications
│   ├── requirements.txt
│   └── tests/                   # per-app tests (see §10)
└── frontend/                    # Next.js app
    ├── src/app/                 # (auth) / (dashboard) routes — §9
    ├── src/components/          # ui (shadcn), kanban, charts, forms
    ├── src/lib/                 # api client, auth, utils
    └── src/types/               # API types matching DRF serializers
```

One folder per Django app, one responsibility per app. No duplicate models, no god app.

---

## 5. Database architecture (PostgreSQL)

### 5.1 Entities and relationships

```
Organization 1──* OrganizationMembership *──1 User (Django auth user, extended by profile)
Organization 1──* Project 1──* ProjectMember *──1 User
Project 1──* Milestone
Project 1──* Requirement 1──* TaskRequirement (M2M Requirement ↔ Task)
Project 1──* Sprint 1──* SprintTask *──1 Task
Project 1──* Task 1──* SubTask, TaskDependency, Comment, TimeEntry
Task *──1 User (assignee)      Task *──1 User (reporter)
Project 1──* RiskAssessment 1──* RiskFactor (the explanation rows)
Project 1──* WorkloadRecommendation
Project 1──* GitHubRepository 1──* GitHubEvent
User 1──* Notification
*──* ActivityLog (actor, action, object type + id, timestamp)
```

### 5.2 Core tables (columns that matter — full DDL comes from Django migrations in Phase 2)

- **User** — Django `AbstractUser`: email (unique, login), name, password hash (PBKDF2/Argon2 via Django), `is_active`, `created_at`. Profile fields (skills, capacity_hours_per_week, avatar) on a `UserProfile` 1-to-1 table, not on the auth table.
- **Organization** — `id, name, slug, created_by, created_at`.
- **OrganizationMembership** — `organization, user, role (admin/manager/developer), joined_at`. Unique `(organization, user)`.
- **Project** — `id, organization, name, slug, description, status (planning/active/on_hold/completed/archived), start_date, end_date, created_by, created_at`. Index on `(organization, status)`.
- **ProjectMember** — `project, user, role, joined_at`. Unique `(project, user)`.
- **Milestone** — `project, title, description, due_date, status, created_at`.
- **Requirement** — `id, project, req_id (e.g. REQ-001, unique per project), title, description, type (functional/non_functional), priority (low/medium/high/critical), status (draft/approved/implemented/verified/deferred), source, created_by, version, created_at, updated_at`. `version` increments on every change; changes are logged.
- **Task** — `id, project, title, description, status (backlog/todo/in_progress/in_review/completed/blocked), priority, assignee, reporter, estimated_hours, actual_hours, due_date, sprint (nullable), created_at, updated_at, completed_at`. Index on `(project, status)`, `(assignee, status)`, `(due_date)`.
- **TaskRequirement** — `task, requirement`. Unique pair. This is the traceability link.
- **TaskDependency** — `task, depends_on_task, type (blocks/is_blocked_by/relates_to)`. Unique pair. Application code must reject cycles.
- **SubTask** — `task, title, status, assignee, due_date`. Completion of a parent is the aggregate of its subtasks + its own status — define this rule in Phase 2 and test it.
- **Comment** — `task, author, body, mentions (M2M User), created_at`. Mentions create notifications.
- **TimeEntry** — `task, user, hours, date, note`. `Task.actual_hours` is the sum of its time entries (denormalised, recomputed on write — never typed in two places).
- **Sprint** — `project, name, goal, start_date, end_date, status (planned/active/completed), created_at`. Unique active sprint per project is enforced in code, not just UI.
- **SprintTask** — `sprint, task`. Unique pair.
- **RiskAssessment** — `project, score (0–100), category (low/medium/high), computed_at, computed_by (system/user), snapshot_json`. One row per computation; history is kept so a manager can see risk over time.
- **RiskFactor** — `assessment, factor_name, value, contribution_points, explanation`. These rows *are* the "WHY" in the UI.
- **WorkloadRecommendation** — `project, task (nullable — for a new task), recommended_user, reason_json, status (pending/approved/rejected), created_at, decided_by, decided_at`. Never applied automatically.
- **GitHubRepository** — `project, repo_full_name, repo_url, default_branch, connected_by, encrypted_token_ref, created_at`. Token itself in encrypted storage, never in this table in plain text.
- **GitHubEvent** — `repository, event_type (pr_opened/pr_merged/issue_opened/issue_closed/push), external_id, title, url, actor_login, linked_task (nullable), occurred_at, payload_summary`. Unique `external_id` per repository (idempotent webhook handling).
- **Notification** — `user, type, title, body, link, is_read, created_at`. Index on `(user, is_read, created_at)`.
- **ActivityLog** — `actor, action, object_type, object_id, project (nullable), details_json, created_at`. Append-only.

### 5.3 API surface (DRF, versioned `/api/v1/`)

Auth: `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`.
Organisations / users: `GET/POST /organizations/`, `GET /organizations/{id}/members/`, `POST /organizations/{id}/invite/`.
Projects: full CRUD on `/projects/`, `/projects/{id}/members/`, `/projects/{id}/milestones/`, `/projects/{id}/progress/`.
Tasks: full CRUD on `/projects/{id}/tasks/`, plus `/tasks/{id}/comments/`, `/tasks/{id}/time/`, `/tasks/{id}/dependencies/`, `/tasks/{id}/subtasks/`, `PATCH /tasks/{id}/status/` (Kanban moves go through this — one endpoint, audited).
Sprints: `/projects/{id}/sprints/`, `/sprints/{id}/tasks/`, `/sprints/{id}/report/`.
Requirements: `/projects/{id}/requirements/`, `/requirements/{id}/tasks/`, `/projects/{id}/traceability/` (the matrix + summary counts).
Intelligence: `POST /projects/{id}/risk/analyze/` → creates a `RiskAssessment`; `GET /projects/{id}/risk/latest/`; `GET /projects/{id}/risk/history/`; `POST /projects/{id}/workload/recommend/`; `POST /workload-recommendations/{id}/approve|reject/`.
GitHub: `POST /projects/{id}/github/connect/`, `GET /projects/{id}/github/repos/`, `GET /projects/{id}/github/activity/`, `POST /webhooks/github/` (signature-verified, no auth header — HMAC check instead).
AI sprint planning: `POST /projects/{id}/sprints/plan-ai/` → draft plan; `POST /sprint-plans/{id}/approve/` → creates the sprint.
Analytics: `GET /projects/{id}/analytics/contributions/?developer=&from=&to=`, `GET /users/me/workload/`.
Reports: `POST /projects/{id}/reports/` (Celery job) → `GET /reports/{id}/` (PDF download).
Notifications: `GET /notifications/`, `POST /notifications/{id}/read/`, `POST /notifications/read-all/`.

Every list endpoint supports pagination, filtering and ordering. Every endpoint returns consistent error shapes. API documentation is generated from the serializers + a hand-written `docs/api.md` (Rule 12).

---

## 6. Intelligent Risk Analysis Engine — the primary intelligence module

### 6.1 Principle

**Rule-based, explainable, computed from real rows.** No random scores, no invented percentages. If the database has no overdue tasks, the overdue component is 0 — and the UI says so.

### 6.2 Inputs (all read from PostgreSQL at analysis time)

1. Overdue task ratio — tasks past `due_date` and not completed, divided by all non-completed tasks in scope.
2. Blocked task ratio — tasks in `blocked` status, divided by all active tasks.
3. Workload imbalance — spread of assigned estimated hours across active developers (see §6.4).
4. Sprint completion deviation — planned vs actual completion in the current / most recent sprint.
5. Dependency delays — blocked tasks that are blocking other tasks, and overdue tasks on the critical path (tasks other tasks depend on).

Estimated vs actual hours is a supporting signal inside factors 3 and 4 (overrun ratio per completed task), not a separate top-level factor — this avoids double-counting the same lateness twice.

### 6.3 Formula (v1, configurable weights)

```
Risk Score (0–100) =
    30 × OverdueRatio
  + 25 × BlockedRatio
  + 20 × WorkloadImbalance
  + 15 × SprintDeviation
  + 10 × DependencyDelay

where every component is normalised to 0–1.
```

Weights sum to 100 and live in a `RiskConfiguration` table (per organisation, with the defaults above), so a supervisor can ask "what if overdue counted more?" and the answer is a settings change, not a code change. Changing weights does **not** rewrite history — old assessments keep the weights they were computed with, stored in `snapshot_json`.

**Categories:** 0–39 Low, 40–69 Medium, 70–100 High. Thresholds are also configurable.

### 6.4 Worked example (so the formula can be checked by hand)

A project with 20 active tasks: 6 overdue (0.30), 4 blocked (0.20), workload imbalance 0.60 (one developer at 38h vs a 30h capacity, another at 8h), sprint deviation 0.50 (planned 10 tasks, completed 5), dependency delay 0.40 (2 blocked tasks each block 2 others).

Score = 30×0.30 + 25×0.20 + 20×0.60 + 15×0.50 + 10×0.40 = 9 + 5 + 12 + 7.5 + 4 = **37.5 → 38/100, Medium**.

The UI then shows the five factor rows, each with its raw numbers ("6 of 20 tasks overdue"), its points, and a recommended action. If a factor is 0, it is shown as 0 with its raw numbers — never hidden, never faked.

### 6.5 Explanation contract

Every `RiskAssessment` **must** produce: score, category, one row per factor (name, raw value, contribution), a plain-language "Detected problems" list, and a "Recommended actions" list derived from the factors that contributed most (e.g. blocked ratio high → "Resolve blocked dependencies"; workload imbalance high → "Redistribute pending tasks"). The PDF report reuses the same assessment — the report and the dashboard cannot disagree.

### 6.6 Rule-based vs ML — stated plainly

- **v1 (this build): rule-based only.** The formula above is the prediction. It is deterministic, testable with fixed data, and explainable line by line — which is what an FYP examiner can verify.
- **ML (only if justified later):** a scikit-learn model would need labelled historical projects (features as above, label = "project missed its deadline / did not"). DevSync 2.0 starts with no such dataset, so training a model now would mean inventing labels — that is fake analytics and is forbidden by Rule 8. If real labelled data is collected later, the ML work is: dataset document, train/test split, precision/recall reporting, and a comparison showing whether it beats the rule-based score. Until then, the honest label in the UI and report is "Rule-based risk score", never "AI prediction".

---

## 7. Intelligent Workload Optimization

### 7.1 What it does

For a new (or unassigned) task, rank eligible developers by a transparent score:

```
Suitability =
    0.40 × SkillMatch        (task tags vs developer skills)
  + 0.35 × AvailableCapacity (1 − assigned_hours / capacity_hours, clamped 0–1)
  + 0.15 × PastOnTimeRate    (completed on time / completed, from real history; neutral 0.5 if <3 completed tasks)
  + 0.10 × CurrentLoadBalance (fewer open tasks scores higher)
```

Capacity comes from `UserProfile.capacity_hours_per_week` minus the sum of `estimated_hours` of open tasks (minus completed work). Complexity is handled by matching the task's required skills / estimated hours against capacity — a 20-hour task is not recommended to someone with 4 hours free, however good the skill match.

### 7.2 Output and approval

The recommendation shows: developer name, current workload (hours + open tasks), available capacity, matching skills, and one sentence explaining the ranking ("Highest skill match and 18h free this week"). The manager sees the top 3, picks one, and approves. **Approval creates the assignment; the engine never assigns by itself.** Rejected recommendations are stored with the reason — that is useful FYP evidence that the human stays in control.

### 7.3 What it does not do

It does not measure productivity from task counts, does not punish a developer for a single late task, and does not use GitHub commit counts as a performance score (see §10.3).

---

## 8. GitHub integration

- **Connect:** a Project Manager links a repository by full name (`owner/repo`). Authentication is a GitHub Personal Access Token (fine-grained, read-only where possible) or a GitHub App — PAT first for the FYP demo, GitHub App documented as the production path. The token is encrypted at rest (Django field encryption / Fernet with a key from the environment), stored server-side only, and **never returned by any API response**.
- **Linking:** tasks link to issues / PRs by URL or number. The backend validates the link against the GitHub API and stores the external ID.
- **Activity timeline:** PR opened / merged, issue opened / closed, pushes — from REST polling (Celery, e.g. every 15 min for connected repos) **and** from webhooks. Webhooks are verified by HMAC signature, checked for replay (unique `external_id`), and processed idempotently.
- **Display:** repository activity per project, linked activity per task, contribution indicators (PRs linked, issues resolved) — always labelled as activity, never as a productivity score.

---

## 9. AI Sprint Planning Assistant

- **Input:** sprint duration, goals (typed by the manager), available developers (with capacities), pending tasks with estimates.
- **Context sent to the LLM:** only the project's real data — task titles, estimates, priorities, dependencies, developer capacities and current loads, previous sprint completion. No invented tasks.
- **Output:** proposed sprint (tasks, suggested assignments, sprint objectives), flagged potential blockers (dependency chains, overloaded developers), estimated workload per developer.
- **Validation:** the backend parses the LLM response, checks every recommended task exists and is unassigned/pending, checks no developer exceeds capacity, and rejects or repairs invalid items before showing the draft. The manager approves or edits — approval is what creates the sprint.
- **Fallback:** if the Gemini API is unavailable (no key, quota, timeout), the assistant degrades to the **rule-based planner**: sort pending tasks by priority, then dependency order, then fit them into capacity greedily. The UI labels which mode produced the plan ("AI-assisted" vs "Rule-based fallback") — the user is never told AI produced a plan that rules produced.
- **Config:** provider, model and API key are environment variables. The key is never in the repo, never in a frontend response, never in a log.

---

## 10. Analytics, reports, notifications

### 10.1 Contribution analytics

Dashboard per developer / project / date range: tasks completed, pending, delayed, PRs linked, issues resolved, estimated vs actual hours, sprint participation. Filters by developer, project, date range. **Framing rule (from the brief):** these are *contribution indicators*, not productivity scores. The UI says that, and no single "productivity %" is computed from commit or task counts.

### 10.2 PDF reports (Celery → file download)

Per project: overview, overall completion, completed / pending / overdue tasks, risk score + factor breakdown, workload distribution (chart), sprint progress, requirement traceability summary, blockers, recommended actions. Charts rendered server-side (matplotlib) and embedded; layout is a clean professional template (ReportLab / WeasyPrint — decide in Phase 5, record the choice). A report is a snapshot: it stores the `RiskAssessment` id it was generated from.

### 10.3 Notifications

In-app for all events; email where configured. Triggers: task assigned, deadline approaching (Celery daily check), overdue, project invitation, comment mention, sprint started / completed, high-risk alert (score crosses into High). Email is best-effort — failure to send never fails the action that triggered it, and is logged.

---

## 11. UI / UX — 14 pages

Design language: Linear / Vercel / ClickUp — clean, minimal, professional typography, balanced spacing, one consistent design system (shadcn/ui), subtle animations only, responsive, accessible contrast, honest empty states ("No tasks yet — create your first task"), consistent loading and error states. No excessive gradients, no oversized cards, no fake charts, no dead buttons.

Pages: (1) Landing, (2) Auth (login / register / forgot password), (3) Main dashboard, (4) Projects, (5) Project details, (6) Kanban board (drag-and-drop, columns: Backlog / To Do / In Progress / In Review / Completed / Blocked; every move persists via `PATCH /tasks/{id}/status/`), (7) Sprint management, (8) Requirements (+ traceability matrix), (9) Risk analysis dashboard, (10) Workload analytics, (11) GitHub integration, (12) Developer profile, (13) Notifications, (14) Settings.

Every page has a defined empty state, loading state and error state before it is called done.

---

## 12. Security and quality (non-negotiable)

JWT with short access tokens + refresh rotation; secure password hashing (Django defaults); RBAC on every endpoint; Zod + DRF serializer validation on both sides; CORS allow-list (frontend origin only); environment variables for all secrets (`.env.example` committed, `.env` never committed); secure token storage; structured logging; rate limiting on auth endpoints; no secrets in logs, URLs or frontend responses; error handling that never leaks stack traces to the client.

---

## 13. Testing

Pytest / Django tests + frontend tests (Vitest / React Testing Library — decide in Phase 3):

- Auth: login, refresh, expired token, wrong password, role enforcement.
- Projects/tasks: create, edit, archive, permission denials (developer creating a project must fail with 403).
- Requirements: unique `REQ-xxx`, traceability counts, orphan detection.
- Risk: fixed datasets with hand-computed expected scores (including the §6.4 example), weight changes, empty-project score = 0 with explanation.
- Workload: capacity overflow is never recommended; approval flow; rejection stored.
- GitHub webhooks: bad signature rejected, duplicate event ignored, linked task updated.
- Reports: PDF generates, contains the assessment id, handles a project with no data gracefully.
- Every major feature verified through the frontend *and* the backend (Rule: test each module before proceeding).

Seed data: a realistic demo organisation with 2 projects, 8 users, 30+ tasks, 2 sprints, real overdue/blocked/dependency cases — so risk, workload and traceability can be demonstrated without typing data live in front of an examiner. The seed script is committed; demo credentials are documented in the README.

---

## 14. Development roadmap — Phases 1–6

| Phase | Work | Exit criteria (must pass before the next phase) |
|---|---|---|
| **1 — Plan** (this document) | Requirements analysis, repo inspection, architecture, DB design, roadmap | This plan reviewed; ambiguities in §15 answered or explicitly deferred |
| **2 — Backend core** | Django + DRF scaffold, PostgreSQL, JWT auth, RBAC, organisations, projects, tasks, comments, time entries, migrations, API docs | Auth + project/task APIs work via tests; a manager and a developer can be created and their permissions differ |
| **3 — Frontend core** | Next.js scaffold, auth pages, dashboard, projects, Kanban (drag-and-drop, persisted), task detail | A full flow works end-to-end in the browser: login → create project → create task → move it on the board → it stays moved after refresh |
| **4 — Intelligence** | Requirements + traceability matrix, risk engine (§6), workload engine (§7) | Risk score matches hand-computed values on seed data; workload recommendations are explainable and approval-gated |
| **5 — Integrations & reporting** | GitHub connect + webhooks + timeline, AI sprint planner + fallback, contribution analytics, PDF reports, notifications | A sprint plan can be generated, approved and saved; a PDF report matches the dashboard; a GitHub webhook updates the timeline |
| **6 — Hardening** | Full test suite, security review, performance check, deployment (Vercel + Render), docs, README, demo script | Deployed URLs work; tests pass; demo can be run start-to-finish from the README alone |

**Working rule:** keep the app deployable after every phase. No phase ends with a broken `main`.

---

## 15. Ambiguities — decisions I will not invent silently

These need Nouman's answer before (or during) the phase they affect:

1. **Is DevSync 2.0 the FYP, a subject project, or a side project?** This decides the documentation depth (SRS/SDD needed?) and the demo story. VELMORA is already the FYP — is DevSync replacing it, a second project, or practice?
2. **Team / demo users:** solo demo, or a real team? How many developers should the seed data have?
3. **Gemini API key:** does Nouman have one, or should the AI sprint planner be built with the rule-based fallback as the default and Gemini as optional?
4. **GitHub:** personal account or an organisation? Which repositories should the demo connect to — real ones or a small demo repo created for this?
5. **Email:** which provider for notifications (Gmail SMTP, or in-app only for the demo)?
6. **Deployment accounts:** does Nouman have Vercel and Render accounts, or should deployment be documented but done by him later?
7. **GitHub repository for DevSync itself:** create a new repo now, and public or private? (VELMORA/CloudCart precedent: private unless he says otherwise. No repo is created until he says so.)
8. **Language of the UI:** English only, or English + Urdu anywhere?

Until these are answered, the plan assumes: solo FYP-style demo, seed data with a fictional team, Gemini optional (fallback is the default), in-app notifications first with email configurable, deployment documented and deployed only on his go-ahead, and a new private GitHub repo created only when he approves.

**Answered 2026-12-05 by Nouman:**
- Q1 — **Separate project, NOT replacing VELMORA.** VELMORA remains the FYP; DevSync is a separate build.
- Q3 — **He HAS a Gemini API key.** So the AI sprint planner can use Gemini as primary, with the rule-based fallback kept for when the API is unavailable. He will enter the key himself — never in chat.
- Q7 — **Private repo.** DevSync's GitHub repo should be private.

Still open: Q2 (team / demo users), Q4 (which GitHub account / demo repos), Q5 (email provider), Q6 (Vercel / Render accounts), Q8 (UI language — assumed English only until he says otherwise). Phase 2 can start on the defaults for these; they do not block the backend scaffold.

---

## 16. Risks to the project itself

- **Scope creep** — 19 sections is a lot for one build. Mitigation: phases with exit criteria; intelligence modules are the differentiator and are protected, polish is cut first.
- **AI features that look fake** — mitigated by §6.6 and the fallback labelling in §9.
- **GitHub / Gemini availability during the demo** — mitigated by seed data, the rule-based fallback, and a recorded demo video as backup.
- **Free-tier limits** (Render cold starts, Postgres row limits) — documented honestly in the README and the viva Q&A, as was done for CloudCart.

---

## 17. What happens next

1. Nouman reviews this plan and answers the 8 questions in §15 (even briefly — "FYP, solo demo, no Gemini key yet" is enough to proceed).
2. On his go-ahead, **Phase 2** starts: scaffold `backend/` + `frontend/`, PostgreSQL, JWT auth, and the first tested APIs — in small, verified steps, with `PROGRESS.md` updated after each step.
3. No code is generated until he approves the plan and the Phase 2 start.

---

*End of plan. This document lives at `workspace/DevSync/IMPLEMENTATION_PLAN.md`. Update it when an architectural decision changes — do not let it drift from the code.*
