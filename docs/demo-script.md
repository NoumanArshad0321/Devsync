# DevSync 2.0 — Demo Script (Phase 6)

A 10-minute walkthrough for the examiner / supervisor demo. Every
step uses real data from the seed — nothing is typed in live except
the login. Run the app first (see "Setup" below), then follow the
minutes in order.

## Setup (before the demo)

```bash
# Backend
cd backend
source .venv/bin/activate
python manage.py migrate
python manage.py seed_demo
python manage.py runserver        # http://127.0.0.1:8000

# Frontend (second terminal)
cd frontend
npm install
cp .env.example .env.local
npm run dev                        # http://localhost:3000
```

Demo accounts (all password `DemoPass123!` — seed only, change
before any production use):
- `manager` — Project Manager (use this for the whole demo)
- `dev1` — Developer (python/django/react, 40h/week)
- `dev2` — Developer (react/typescript/design, 40h/week)
- `admin` — Organisation admin

## The 10 minutes

### 0:00–1:00 — Login + dashboard
Log in as `manager` (one-click button on the login page). Show the
dashboard: real counts only — projects, total/completed/overdue/
blocked tasks, your open tasks. Say: *"Every number here comes from
the API. There are no invented numbers anywhere in DevSync."*

### 1:00–2:30 — Kanban board
Open **Website Redesign → Board**. Drag a card from **To Do** to
**In Progress**, then refresh the page: the card stays moved. Say:
*"Every move is saved with one API call, and the server is the
source of truth — if the save fails, the card goes back."*

### 2:30–4:00 — Risk, the headline feature
Open **Mobile App Launch → Risk → Run analysis**. The score is
**66/100, Medium**. Open the factor breakdown and read one row out
loud, e.g. *"7 of 9 open tasks overdue — 30 points times 0.78"*.
Say: *"This is rule-based, not a black box. The formula is in
docs/risk-engine.md and the 66 was hand-checked against it. If you
change the weights, old scores keep the weights they were computed
with."* Show the history (re-run the analysis: same score).

### 4:00–5:00 — Requirements + orphans
Open **Website Redesign → Requirements**. Show the traceability
matrix and point at **REQ-004 "Payments are processed securely"**,
flagged in red: it has no linked task. Say: *"An orphan requirement
is a promise with no work behind it. DevSync shows it instead of
hiding it."*

### 5:00–6:00 — Workload
Open **Mobile App Launch → Workload**. The table shows dev1 loaded
and dev2 nearly idle. Click **Recommend** for a pending task: the
top 3 appear with skills, current load and free capacity. Approve
one — the task is assigned. Say: *"The engine recommends, the
manager decides. It never reassigns anything by itself."*

### 6:00–7:30 — AI sprint planning (with honest labelling)
Open **Website Redesign → Sprints → Plan with AI**. Enter a goal
("Ship the beta") and 14 days, then generate the draft.
- **With a Gemini key** (put `GEMINI_API_KEY=...` in `backend/.env`
  and restart first): the draft is labelled **"AI-assisted"**.
- **Without a key:** the same flow returns a draft labelled
  **"Rule-based fallback"** with the reason why.
Say: *"The draft is validated before you see it — every task must
exist and be pending, nobody is assigned over capacity. Approving
is the only thing that creates the sprint."* Approve it, then show
the new sprint in the list.

### 7:30–8:30 — GitHub + PDF report
Open **Website Redesign → GitHub**: if nothing is connected it says
so plainly ("not connected") — never fake activity. Connect the
public repo `NoumanArshad0321/Devsync` with no token: it validates
as public and Sync pulls real public events.
Then **Reports → Generate**: download the PDF and open it. Point
at the risk section: it prints the same assessment id as the
dashboard. Say: *"The report and the dashboard cannot disagree —
they reuse the same risk assessment."*

### 8:30–10:00 — Notifications + close
Click the bell (top right): the task assignment from minute 5:00
is there. Mark it read. Close with one line: *"DevSync 2.0 is a
project manager's evidence kit: risk with a receipt, workload with
a human in charge, and every integration labelled for what it is."*

## If something goes wrong live

- **Backend not responding:** check the backend terminal is running
  (`runserver`); on Render, the free service sleeps — open the URL
  once and wait 30–60 seconds for the cold start.
- **Login fails:** the seed users only exist after `seed_demo`;
  re-run it (it is safe to run twice).
- **AI plan says "Rule-based fallback":** that is correct behaviour
  when no Gemini key is set — say so, and show the badge. Do not
  pretend it is AI.
- **GitHub shows "not connected":** that is correct until a repo is
  connected — connect the public DevSync repo live (no token needed).

## Viva questions — one-line answers (the honest limits)

- *"Is the risk score machine learning?"* — **No.** Rule-based and
  explainable; the formula is in `docs/risk-engine.md`. ML would
  need labelled historical projects, which do not exist yet.
- *"Did you test against PostgreSQL?"* — **Not locally.** No
  Postgres server was available in the build machine; the config is
  in place and the first real Postgres test is the Render deploy
  (see `docs/deployment.md` Part 1 step 5). Local tests ran on
  SQLite.
- *"Has the AI planner called Gemini for real?"* — **Not from this
  codebase yet.** It was verified with mocked responses only; demo
  it with a real key before claiming end-to-end AI planning works.
- *"Why no Celery / background jobs?"* — Reports generate
  synchronously and GitHub sync is on-demand + webhooks. Fast
  enough at demo size; a background worker is the documented next
  step, not a hidden gap.
- *"How do you know a developer cannot do a manager's job?"* —
  Backend tests in `apps/accounts/tests_security.py` call the API
  directly as a developer: 403 for manager actions, 404 for other
  projects' data. Frontend hiding is presentation only.
- *"How many tests?"* — Backend 115, frontend 48 (Phase 6 final
  counts — see PROGRESS.md). Both suites were re-run from a clean
  state in Phase 6.
- *"Where is it deployed?"* — See PROGRESS.md Phase 6: the Vercel
  frontend URL if the deploy succeeded, otherwise the exact
  blocker and the steps in `docs/deployment.md`.
