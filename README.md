# DevSync 2.0 — Intelligent Software Project Management & Developer Collaboration Platform

**DevSync 2.0** is a platform for small software teams and university
software-engineering project teams to manage projects — and to
**understand** them: is the project at risk, who is overloaded, which
requirements have no work behind them, and what should the manager do
next. Every intelligent claim is traceable to real database records.

## What makes it different from a task tracker

1. **Explainable risk** — a score with the exact reasons behind it,
   not a black-box number. Rule-based, hand-checkable
   (`docs/risk-engine.md`).
2. **Recommend, not reassign** — workload suggestions a manager
   approves; the system never moves work by itself.
3. **Requirement traceability** — every requirement either has linked
   tasks or is visibly flagged as an orphan.
4. **Real GitHub activity** — issues, PRs and commits linked to
   tasks, never typed-in commit counts.
5. **AI sprint planning, honestly labelled** — Gemini when a key is
   set, a rule-based fallback when it is not, and the draft always
   says which one made it.

## Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15 + TypeScript + Tailwind CSS 4, shadcn/ui-style components |
| Backend | Django 5.1 + Django REST Framework, JWT auth, role-based permissions |
| Database | PostgreSQL (production) / SQLite (local dev fallback only) |
| Intelligence | Rule-based risk engine + workload engine (Python, no ML claims) |
| Integrations | GitHub REST API + webhooks, Gemini API (sprint planning) |
| Reports | PDF via ReportLab, reusing the dashboard's risk assessment |

## Quick start (local)

```bash
# Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # edit SECRET_KEY etc.
python manage.py migrate
python manage.py seed_demo  # demo data (safe to run twice)
python manage.py runserver  # http://127.0.0.1:8000

# Frontend (second terminal)
cd frontend
npm install
cp .env.example .env.local
npm run dev                 # http://localhost:3000
```

Demo accounts (all password `DemoPass123!` — seed only):
`manager` (Project Manager), `dev1`, `dev2` (Developers), `admin` (Admin).

## Tests

```bash
cd backend && python manage.py test    # 115 tests
cd frontend && npm test                # 48 tests
cd frontend && npm run typecheck && npm run build
```

## Docs

- `IMPLEMENTATION_PLAN.md` — architecture, database design, API, roadmap
- `PROGRESS.md` — phase-by-phase progress log (what was built, tested, pushed)
- `docs/api.md` — full API endpoint list
- `docs/risk-engine.md` — the risk formula, worked examples, demo check
- `docs/security-review.md` — Phase 6 security audit (what was checked/fixed/open)
- `docs/deployment.md` — deploy to Render + Vercel, step by step
- `docs/demo-script.md` — the 10-minute demo walkthrough + viva answers

## Honest limits (read before the demo)

- **PostgreSQL was not tested locally** — no Postgres server was
  available in the build machine. The config is in place; the first
  real Postgres test is the Render deploy (see `docs/deployment.md`).
- **No real Gemini call yet** — the AI planner was verified with
  mocked responses only. Demo it with a real key first.
- **No Celery** — PDF reports generate synchronously; GitHub sync is
  on-demand + webhooks. No background workers yet.
- **No SMTP** — notifications are in-app; email is best-effort only
  when configured, and has not sent a real email yet.
- **Demo password** `DemoPass123!` is seed-only. Change it (or delete
  the seed users) before any production use.

## Project status

All 6 phases built and tested (2026-12-05). See `PROGRESS.md` for the
per-phase detail, test counts, GitHub pushes and the deployment status.
