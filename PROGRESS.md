# DevSync 2.0 — Progress Log

## Phase 1 — Plan (done 2026-12-05)
- Inspected `workspace/DevSync/`: no existing repository, no code — greenfield build. Only README.md existed.
- Delivered `IMPLEMENTATION_PLAN.md`: architecture (Next.js + Django DRF + PostgreSQL), full database design, API surface, explainable rule-based risk formula (30/25/20/15/10 weights), workload recommendation algorithm, GitHub + AI sprint planning design, testing and deployment plan, and 8 open questions for Nouman.
- No code built yet, as instructed. Awaiting Nouman's review and answers to the 8 questions before Phase 2.

**Answers received 2026-12-05:** DevSync is a SEPARATE project, not replacing VELMORA; Nouman HAS a Gemini API key (he will enter it himself, never in chat); GitHub repo should be PRIVATE. Plan updated accordingly (§15). Still open: demo team size, demo GitHub repos, email provider, Vercel/Render accounts, UI language — Phase 2 can start on defaults for these.

## Phase 2 — Backend core (done 2026-12-05)
- Django 5.1.4 + DRF 3.15.2 project in `backend/` (`config/` package, apps under `apps/`): `accounts` (custom User via AbstractUser, UserProfile with skills + capacity_hours_per_week, Organization, OrganizationMembership with admin/manager/developer roles), `projects` (Project with progress %, ProjectMember, Milestone), `tasks` (Task with 6 statuses, SubTask, TaskDependency with cycle rejection, Comment with mentions, TimeEntry), `common` (append-only ActivityLog, shared pagination, consistent `{"error": {...}}` shape, test helpers).
- JWT auth (Simple JWT, rotating refresh + blacklist): register, login, refresh, logout, me. Django default password hashing. CORS allow-listed to the frontend origin via env.
- RBAC enforced on the backend: org admins manage organisations, org managers create projects, project managers create/assign tasks and manage members/milestones, developers only view their projects and change the status of tasks assigned to them. Non-members get 404 (not 403) so existence is never leaked.
- REST API under `/api/v1/` per plan §5.3 (auth, organisations + invite, projects + members + milestones + progress, tasks nested under projects + flat detail, `PATCH /tasks/{id}/status/` Kanban endpoint, subtasks, dependencies, comments, time). Pagination (20/page), filtering/search/ordering. Docs in `docs/api.md`.
- `Task.actual_hours` is derived: sum of TimeEntry rows, recomputed on save/delete. `completed_at` set automatically. Dependency cycles rejected (400).
- Demo seed command `python manage.py seed_demo` (demo-only, idempotent): org "DevSync Demo", users admin/manager/dev1/dev2 (password `DemoPass123!`), project "Website Redesign" with 6 tasks (1 overdue, 1 blocked, 1 dependency), milestone, comments, time entries.
- **Tests: 48 tests, all passing** (`python manage.py test`, run 2026-12-05, ~67s): auth (register/login/wrong password/refresh/expired token/logout blacklist), organisations, projects, tasks, dependency cycles, actual_hours aggregation, activity log. Two failures found and fixed during the run (logout needed AllowAny; TimeEntry date default returned a datetime).
- **Committed locally 2026-12-05 (4 commits, branch main, 67 files, no remote yet):** `4f38713` "I added the DevSync 2.0 implementation plan and progress log", `8a63916` "I set up the Django project with PostgreSQL configuration and JWT authentication", `5df46a9` "I added user accounts, organisations and role-based permissions", `43e0fbd` "I added project and task management APIs with tests". Verified clean — no .venv, __pycache__, .env or db.sqlite3 committed. Frontend (`frontend/`) left untracked — Phase 3 is still building, it will be committed separately when done. **Push is waiting on Nouman:** he is creating the private GitHub repo himself (as with CloudCart); once it exists and the Muse GitHub App can see it, push these 4 commits to it.
- **Live smoke test passed** (runserver + curl, 2026-12-05): login 200, projects list, progress endpoint (6 tasks, 1 completed, 1 overdue, 1 blocked, 17%), task filter, developer POST /projects/ → 403.
- **NOT done / still open:** PostgreSQL was NOT available in the build VM (no server, no Docker), so the backend ran and was tested on the SQLite local-dev fallback only. `DATABASE_URL` + psycopg config is in place for Postgres, but Postgres behaviour is UNTESTED and must be verified on Render/Railway in Phase 6 — do not claim otherwise. No frontend, no requirements/sprints/risk/workload/GitHub/AI/reports/notifications/Celery (Phases 3–5). No GitHub repo created, nothing deployed.
- **How to run:** `cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && cp .env.example .env && python manage.py migrate && python manage.py seed_demo && python manage.py runserver` — then `python manage.py test` for the suite.

## Phase 3 — Frontend core (not started)
## Phase 4 — Intelligence (not started)
## Phase 5 — Integrations & reporting (not started)
## Phase 6 — Hardening & deployment (not started)
