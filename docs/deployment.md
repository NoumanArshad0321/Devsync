# DevSync 2.0 — Deployment Guide (Phase 6)

How to put DevSync on the public internet: Django API + PostgreSQL
on Render, Next.js frontend on Vercel. Nothing here costs money on
the free tiers, and nothing here needs a secret to be typed into
chat — every secret is entered in a dashboard by the project owner.

## What you need before you start

1. A GitHub account with the DevSync repo:
   https://github.com/NoumanArshad0321/Devsync (public at the time
   of writing; the deploy steps work the same for a private repo).
2. A Render account (https://render.com — sign up with GitHub).
3. A Vercel account (https://vercel.com — sign up with GitHub).
4. Your Gemini API key (you already have one). You will paste it
   into Render yourself; never put it in chat, in git, or in a file.

## Part 1 — Backend + PostgreSQL on Render (~15 minutes)

1. In Render, click **New + → Blueprint** and pick the DevSync repo.
   Render reads `backend/render.yaml` and proposes two things: a
   web service `devsync-backend` and a database `devsync-db`.
2. Click **Apply**. Render asks for the values marked `sync: false`:
   enter your `GEMINI_API_KEY` (leave it blank if you want to demo
   the rule-based planner first — the app works without it).
   `SECRET_KEY` and `GITHUB_TOKEN_KEY` are generated for you.
3. Wait for the first deploy to finish (a few minutes; the free
   tier builds slowly the first time). Render runs the build command
   (`pip install` + `collectstatic`) and the start command
   (`migrate` + gunicorn) for you.
4. Verify the backend is up — open in a browser (replace the host
   with your real Render URL):
   - `https://<your-service>.onrender.com/api/v1/health/` → `{"status": "ok"}`
   - `https://<your-service>.onrender.com/api/v1/projects/` → `401`
     (401 is correct: it proves auth is enforced, not broken).
5. Verify against **PostgreSQL** (this is the step Phase 6 could not
   do locally — there was no Postgres server in the build machine):
   - In the Render dashboard, open the web service → Shell, then run:
     ```bash
     cd backend
     python manage.py migrate
     python manage.py seed_demo
     python manage.py test
     ```
     All tests must pass against Postgres. If a test fails only on
     Postgres (for example a SQLite-only behaviour), that is a real
     bug — fix it before the demo, do not just switch back to SQLite.
   - Then smoke-test the API from your own computer:
     ```bash
     curl -X POST https://<your-service>.onrender.com/api/v1/auth/login/ \
       -H "Content-Type: application/json" \
       -d '{"username": "manager", "password": "DemoPass123!"}'
     ```
     You should get an access token back. Use it to list projects and
     run a risk analysis on "Mobile App Launch" — it must still be
     66/100 Medium (the hand-checked score in `docs/risk-engine.md`).
6. Update the frontend URL: once Vercel gives you a frontend URL
   (Part 2), set `FRONTEND_URL` in Render to that exact URL
   (e.g. `https://devsync-frontend.vercel.app`) and redeploy, so the
   browser is allowed to call the API (CORS).

### Render free-tier limits (say these out loud in the viva)

- **Cold starts:** the free web service sleeps after ~15 minutes of
  no traffic and takes 30–60 seconds to wake up. The first page load
  of the demo will be slow — open the site once before the demo.
- **PostgreSQL free tier:** 1 GB storage, expires after 90 days on
  the current free plan. The database is *not* wiped on redeploy
  (unlike Render's old free SQLite-on-disk setups), but it is not
  backed up either — export anything important before the 90 days.
- **No background workers on free:** there is no Celery worker.
  PDF reports generate synchronously in the request and GitHub
  sync is on-demand + webhooks only. That is a documented design
  choice, not a missing feature — see `docs/api.md`.

## Part 2 — Frontend on Vercel (~5 minutes)

1. In Vercel, click **Add New → Project** and import the DevSync repo.
2. Set the **Root Directory** to `frontend` (the repo has backend +
   frontend in one repo; Vercel must build only the frontend).
   Framework preset: Next.js. Build command and output are detected
   automatically (`npm run build`).
3. Add one environment variable:
   - `NEXT_PUBLIC_API_URL` = `https://<your-service>.onrender.com/api/v1`
     (your real Render URL from Part 1 — do not use localhost here).
4. Click **Deploy**. Vercel gives you a URL like
   `https://devsync-frontend.vercel.app`.
5. Open it: the landing page loads, log in as `manager` /
   `DemoPass123!`, and check the dashboard, the Kanban board and the
   Risk page (Mobile App Launch → 66/100 Medium).
6. Go back to Render and set `FRONTEND_URL` to this URL (Part 1,
   step 6) if you have not already.

### Vercel free-tier limits

- Hobby plan: 100 GB bandwidth/month, 6,000 build minutes/month —
  far more than this demo needs. No server-side work happens on
  Vercel: every API call goes to Render.

## Part 3 — After deploying

- **Daily deadline reminders:** Render's free tier has no cron, so
  run `python manage.py check_deadlines` from the Render shell when
  needed, or use Render's paid cron job later. The app works fine
  without it — only the deadline reminder emails/notifications pause.
- **Changing the Gemini key:** change `GEMINI_API_KEY` in Render and
  redeploy (or restart) the service. The key is never in git.
- **Changing the GitHub webhook secret:** reconnect the repo in the
  app (Project → GitHub); a fresh secret is shown once.
- **Logs:** Render dashboard → Logs for the backend; Vercel
  dashboard → Deployments → Logs for the frontend. Both show the
  same errors you would see locally with `runserver` / `npm run dev`.

## What Phase 6 could NOT deploy (honest status)

- **Render was not deployed from this machine:** there is no Render
  account or connector here, and deploying needs Nouman's Render
  account + GitHub access. `backend/render.yaml` is ready and the
  start/build commands were verified locally (see below).
- **Vercel:** the Vercel connector *is* connected in this
  environment, so a frontend deploy was attempted — see PROGRESS.md
  Phase 6 for the result (URL or blocker).
- **PostgreSQL was not tested locally:** no Postgres server and no
  Docker in the build machine. The `DATABASE_URL` / psycopg config
  is in place and `manage.py check` passes; the first real Postgres
  test is step 5 above, on Render. Do not claim Postgres works until
  that step passes.

## Verified locally in Phase 6 (so the configs are not guesses)

- `python manage.py check` — no issues.
- `python manage.py collectstatic --noinput` — 163 static files
  collected (WhiteNoise serves them in production).
- `GET /api/v1/health/` — 200 `{"status": "ok"}` without auth;
  `GET /api/v1/projects/` — 401 without auth.
- Full test suites re-run from a clean state (see PROGRESS.md).
