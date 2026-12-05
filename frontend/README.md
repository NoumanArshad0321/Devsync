# DevSync 2.0 — Frontend (Phases 3–4)

Next.js (App Router) + TypeScript frontend for DevSync 2.0. It talks only
to the Django REST API (Phase 2) — it never touches the database directly.

## Stack

| Piece | Version |
|---|---|
| Next.js (App Router) | 15.x |
| React | 19.x |
| TypeScript | 5.x |
| Tailwind CSS | 4.x |
| shadcn/ui-style components | hand-written in `src/components/ui/` (same pattern: `cva` variants + `cn`) |
| Lucide icons | `lucide-react` |
| HTTP | Axios, with JWT attach + refresh (`src/lib/api.ts`) |
| Forms | React Hook Form + Zod |
| Tests | Vitest + React Testing Library |

## Setup

```bash
cd frontend
npm install
cp .env.example .env.local   # then check NEXT_PUBLIC_API_URL
npm run dev                  # http://localhost:3000
```

The backend must be running first (see `../backend/README.md`):
`python manage.py seed_demo` then `python manage.py runserver`.
The frontend defaults to `http://localhost:8000/api/v1`.

## Demo accounts (from the Phase 2 seed)

All with password `DemoPass123!`: `manager` (Project Manager),
`dev1`, `dev2` (Developers), `admin` (Admin). The login page also has
one-click buttons for each of them.

## Pages (Phase 3)

- `/` — landing page (public; logged-in users go to the dashboard)
- `/login`, `/register` — auth (React Hook Form + Zod, backend errors shown)
- `/dashboard` — real counts from the API only (projects, tasks, completed, overdue, blocked, your open tasks)
- `/projects` — project list; "New project" only for org admins/managers (the backend still returns 403 for anyone else)
- `/projects/[id]` — project details: progress, members, milestones, task list, create task (manager only)
- `/projects/[id]/board` — Kanban board, drag-and-drop across all six columns; every move is saved with `PATCH /tasks/{id}/status/` and survives a refresh
- `/projects/[id]/tasks/[taskId]` — task detail: edit (manager: all fields; assignee: status only), subtasks, dependencies, time entries, comments

## Pages (Phase 4 — intelligence)

- `/projects/[id]/requirements` — requirements list/create/edit, link/unlink tasks, traceability matrix with summary counts; orphan requirements (no linked task) are flagged in red
- `/projects/[id]/risk` — rule-based risk dashboard: score, category, factor-by-factor breakdown with raw numbers, detected problems, recommended actions, history. The score is computed by the backend, never by the frontend
- `/projects/[id]/workload` — per-developer workload table and recommendations: pick an existing task or describe a new one, approve or reject the top 3. Approving is what assigns the task

## Auth notes

- JWT access + refresh tokens are stored in `localStorage` and sent as
  `Authorization: Bearer <token>`. Known trade-off: httpOnly cookies
  would be safer against XSS, but the Phase 2 backend issues Simple JWT
  bearer tokens. Tokens are never logged.
- On a 401 the client refreshes the token once and retries the request;
  if the refresh fails it logs the user out and returns to `/login`.

## Tests

```bash
npm test          # Vitest, run once
npm run typecheck # tsc --noEmit
npm run build     # production build
```

Tests cover the Kanban helpers, permission helpers, the API client's
JWT refresh flow, the service wrappers (Kanban move hits the right
endpoint), the Kanban board component, the Projects page role
hiding, and the Phase 4 intelligence helpers + service wrappers
(risk analyse, requirement linking, workload recommend/approve).
See `src/**/__tests__/`.

## Pages (Phase 5 — integrations & reporting)

- `/projects/[id]/sprints` — sprint list/create, add/remove tasks,
  start/complete, report view; `/projects/[id]/sprints/plan` — AI
  sprint planner (draft labelled "AI-assisted" or "Rule-based
  fallback", manager approval creates the sprint)
- `/projects/[id]/github` — connect a repo, sync, activity timeline,
  link a task to an issue/PR; says "not connected" when empty
- `/projects/[id]/analytics` — contribution indicators (never a
  productivity score), filterable by developer and date
- `/projects/[id]/reports` — generate and download the PDF report
- `/notifications` — in-app notifications with an unread badge

## Not built yet (later work)

Celery workers for background jobs. See `../IMPLEMENTATION_PLAN.md` and `../PROGRESS.md`.
