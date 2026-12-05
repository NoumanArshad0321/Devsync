# DevSync 2.0 — Backend (Phase 5)

Django 5.1 + Django REST Framework API for DevSync 2.0: JWT auth,
role-based permissions, organisations, projects, tasks, an
append-only activity log, and (Phase 5) sprints, AI sprint planning,
GitHub integration, contribution analytics, PDF reports and
notifications.

## Stack

| Piece | Version |
|---|---|
| Python | 3.12 |
| Django | 5.1.4 |
| Django REST Framework | 3.15.2 |
| djangorestframework-simplejwt | 5.3.1 |
| django-cors-headers | 4.6.0 |
| django-filter | 24.2 |
| PostgreSQL driver | psycopg 3.2.1 |

## Database — read this first

**Production database is PostgreSQL**, configured through
`DATABASE_URL` (see `.env.example`).

**PostgreSQL was NOT available in the build VM** (no server, no
Docker), so Postgres behaviour was **not tested locally**. Local
development falls back to SQLite (`db.sqlite3`) when `DATABASE_URL`
is unset. That fallback is for booting and testing only — never use
SQLite in production, and verify against a real PostgreSQL instance
on Render/Railway in Phase 6 before the demo.

## Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then edit SECRET_KEY etc.
python manage.py migrate
python manage.py createsuperuser   # optional, for /admin/
python manage.py runserver         # http://127.0.0.1:8000/
```

## Demo data (demo only — never in production)

```bash
python manage.py seed_demo
```

Creates organisation "DevSync Demo", project "Website Redesign"
(6 tasks, 1 overdue, 1 blocked, 1 dependency) and four users,
all with password `DemoPass123!`: `admin`, `manager`, `dev1`, `dev2`.
Safe to run twice.

Phase 4 added a second demo project, **"Mobile App Launch"** — deliberately
unhealthy so the risk dashboard has something real to show (7 of 9 open
tasks overdue, 5 blocked, one developer at 40h/40h vs another at 2h/40h,
all 4 dependencies delayed). Its hand-computed risk score is **66/100,
Medium** — run `POST /projects/{id}/risk/analyze/` on it and check.
The seed also adds requirements to both projects (including one orphan,
REQ-004 "Payments are processed securely", with no linked task) and sets
developer skills (`dev1`: python/django/react, `dev2`: react/typescript/design)
used by the workload engine.

Phase 5 added an active sprint to "Website Redesign" ("Sprint 1 — Beta",
4 tasks, 1 completed — deviation 0.75, the project to check the risk
engine's sprint factor on). "Mobile App Launch" deliberately has no
sprint, so its hand-checked 66/100 risk score is unchanged.

## Phase 5 — environment variables

See `.env.example` for the full list. The Phase 5 additions:

- `GEMINI_API_KEY` — Gemini key for the AI sprint planner. Enter it in
  `.env` yourself; never in chat, never in git, never logged. Leave it
  blank and the planner falls back to rules (and says so). `GEMINI_MODEL`
  defaults to `gemini-2.5-flash`.
- `GITHUB_TOKEN_KEY` — Fernet key that encrypts stored GitHub tokens.
  Generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
  If blank, a key is derived from `SECRET_KEY` (dev fallback — rotating
  `SECRET_KEY` then makes stored tokens unreadable).
- Email (`EMAIL_HOST` etc.) — notifications are in-app first; email is
  best-effort and only attempted when `EMAIL_HOST` is set. With the
  console backend, mail is printed to the server log instead.

Deadline reminders need a scheduler (cron in production, manual in dev):

```bash
python manage.py check_deadlines   # tasks due within 2 days or overdue, once per task per day
```

## Tests

```bash
python manage.py test
```

115 tests, all passing (verified 2026-12-05, Phase 6). They cover auth
(register / login / wrong password / refresh / expired token /
logout blacklist), organisations (invite permissions, non-member
404), projects (manager-only creation, progress counts),
tasks (status changes, permission denials), dependency cycle
rejection, `actual_hours` aggregation from time entries, the
read-only activity log, requirements (sequential REQ-001 IDs,
version bumps, linking, traceability counts, orphan detection),
risk scoring (hand-computed scores incl. the plan §6.4 example
38/100, empty project = 0, weight changes affect future
assessments only), and workload (capacity overflow never
recommended, approval creates the assignment, rejection stored),
plus Phase 5: sprint CRUD + one-active-sprint rule + sprint report,
risk changing with real sprint data (+11 points for 0.75 deviation),
AI planner validation (invalid task dropped, over-capacity dropped,
rule fallback with no key, manager-only approve), GitHub webhook
(bad signature rejected, duplicate delivery ignored, valid event
stored and linked, token never in any response), contribution
analytics counts/filters, PDF report bytes + assessment id + empty
project, notifications (assignment, mention, read/read-all, deadline
command once per day).

## API

Base URL: `/api/v1/`. Full endpoint list: `../docs/api.md`.

Auth: send `Authorization: Bearer <access_token>` on every request.
Access tokens live 60 minutes; refresh with `POST /auth/refresh/`.

Error shape (every error):

```json
{"error": {"code": "not_found", "message": "...", "details": {}}}
```

## Roles (enforced on the backend, not the frontend)

- **Admin** (per organisation): manages users/organisations, sees
  all projects in the organisation.
- **Project Manager**: creates projects, invites members, creates /
  assigns tasks, manages milestones.
- **Developer**: sees only projects they belong to; can change the
  status of tasks assigned to them (and nothing else on a task),
  comment, and log their own time.

Non-members get **404** (not 403) for projects/organisations/tasks
they cannot see, so the API never confirms that something exists.

## Project layout

```
backend/
  config/          # settings, urls, wsgi, asgi
  apps/
    accounts/      # User, UserProfile, Organization, memberships, JWT
    projects/      # Project, ProjectMember, Milestone
    tasks/         # Task, SubTask, TaskDependency, Comment, TimeEntry
    requirements/  # (Phase 4) Requirement, TaskRequirement, traceability
    intelligence/  # (Phase 4) risk engine, workload engine, recommendations
    sprints/       # (Phase 5) Sprint, SprintTask, SprintPlan, AI planner (Gemini + rule fallback)
    github_integration/  # (Phase 5) repos, encrypted tokens, events, webhooks, task links
    analytics/     # (Phase 5) contribution indicators (no productivity score)
    reports/       # (Phase 5) PDF reports (ReportLab, synchronous generation)
    notifications/ # (Phase 5) in-app notifications, best-effort email
    common/        # ActivityLog, pagination, error shape, test helpers
  requirements.txt
  manage.py
```

## Intelligence (Phase 4 — rule-based, explainable)

- **Requirements:** `Requirement` (auto `REQ-001` IDs, version bumps on
  change) linked to tasks via `TaskRequirement`; traceability matrix at
  `GET /projects/{id}/traceability/`.
- **Risk:** `Score = 30×Overdue + 25×Blocked + 20×Workload + 15×Sprint
  + 10×Dependency`, each component 0–1, weights configurable per
  organisation and frozen into each assessment's snapshot. Sprint
  deviation is honestly 0 until sprints exist (Phase 5). Full formula,
  worked examples and the demo check: `../docs/risk-engine.md`.
- **Workload:** suitability = 0.40×SkillMatch + 0.35×AvailableCapacity
  + 0.15×PastOnTimeRate + 0.10×LoadBalance. Developers who cannot fit
  the task are excluded, never just ranked last. Only a manager's
  approval assigns a task — the engine never does.

## Phase 6 — hardening & deployment

- **Rate limiting:** DRF throttling on every endpoint, with a
  stricter `login` (60/min) / `register` (20/min) scope on auth.
  Tested: repeated failed logins return 429.
- **Production defaults:** `DEBUG` defaults to `False`; secure
  cookies + `SECURE_PROXY_SSL_HEADER` outside DEBUG; WhiteNoise
  serves static files; `gunicorn` is the production server.
- **Health check:** `GET /api/v1/health/` → `{"status": "ok"}`,
  no auth, for Render's health check.
- **Performance:** project progress is 1 aggregate query (was 6
  COUNTs); sprint counts are 1 query; the risk engine fetches all
  developers in 1 query. Bounded-query tests in
  `apps/intelligence/tests_performance.py` and security tests in
  `apps/accounts/tests_security.py`.
- **Deployment configs:** `render.yaml` (Render web service +
  managed PostgreSQL) and `docs/deployment.md` (Render + Vercel,
  step by step). Full audit: `../docs/security-review.md`.

## Not built yet

Celery workers (background PDF generation / GitHub polling) and
automated dependency-vulnerability scanning. See
`../IMPLEMENTATION_PLAN.md` and `../PROGRESS.md`.
