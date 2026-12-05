# DevSync 2.0 — Backend (Phase 2)

Django 5.1 + Django REST Framework API for DevSync 2.0: JWT auth,
role-based permissions, organisations, projects, tasks, and an
append-only activity log.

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

## Tests

```bash
python manage.py test
```

48 tests, all passing (verified 2026-12-05). They cover auth
(register / login / wrong password / refresh / expired token /
logout blacklist), organisations (invite permissions, non-member
404), projects (manager-only creation, progress counts),
tasks (status changes, permission denials), dependency cycle
rejection, `actual_hours` aggregation from time entries, and the
read-only activity log.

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
    common/        # ActivityLog, pagination, error shape, test helpers
  requirements.txt
  manage.py
```

## Not built yet (later phases)

Requirements traceability, risk engine, workload engine, sprints,
GitHub integration, AI sprint planning, PDF reports, notifications,
Celery workers. See `../IMPLEMENTATION_PLAN.md` and `../PROGRESS.md`.
