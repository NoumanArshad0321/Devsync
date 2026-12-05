# DevSync 2.0 — Security Review (Phase 6)

Date: 2026-12-05. Reviewer: the Phase 6 pass (code audit + tests).
Scope: the whole codebase as of Phase 5, plus the Phase 6 fixes
listed under "Fixed in Phase 6". This is a code-level review with
tests, not a penetration test — no external scanner was run, and no
dependency-vulnerability scan was run (see "Still open").

## What was checked, and the result

### 1. JWT authentication — PASS
- Access tokens live 60 minutes, refresh tokens 7 days
  (`SIMPLE_JWT` in `config/settings.py`).
- Refresh rotation is ON and rotated tokens are blacklisted
  (`ROTATE_REFRESH_TOKENS`, `BLACKLIST_AFTER_ROTATION`), so a
  stolen refresh token stops working after one use.
- Logout blacklists the refresh token (tested: reuse after logout
  fails).
- Expired access tokens are rejected (tested with a hand-expired token).
- Passwords are hashed with Django's default hasher (PBKDF2) plus
  the four standard validators (similarity, length, common, numeric).

### 2. Role-based access control — PASS (with new Phase 6 tests)
- Every API view defaults to `IsAuthenticated` (global
  `DEFAULT_PERMISSION_CLASSES`); the only `AllowAny` endpoints are
  register, login, logout (the refresh token is the credential
  there), and the public health check.
- Manager-only actions check `can_manage_project` on the backend:
  project create/edit, member management, task assignment, sprint
  create/plan/approve, GitHub connect, report generation, workload
  approve, requirement create/link.
- Non-members get **404, not 403**, for projects, organisations and
  tasks, so the API never confirms that something exists.
- Phase 6 added `apps/accounts/tests_security.py` proving, by direct
  API calls (not through the UI): a developer gets 403 for sprint
  planning in their own project and 404 in a project they are not a
  member of; 404 for another project's analytics, risk analysis,
  workload recommendations, GitHub activity and report generation;
  404 when downloading another project's PDF by id; notifications
  are only ever listed/visible for their owner; unauthenticated
  requests to Phase 5 endpoints get 401.

### 3. GitHub tokens — PASS
- Tokens are encrypted at rest with Fernet (AES-128-CBC + HMAC) in
  `apps/github_integration/crypto.py`; the key comes from
  `GITHUB_TOKEN_KEY` (env) or, as a documented dev fallback, is
  derived from `SECRET_KEY` (rotating `SECRET_KEY` then makes stored
  tokens unreadable — the safe failure mode).
- `token_encrypted` and `webhook_secret` appear in NO serializer,
  so they can never leak through an API response. The webhook
  secret is returned exactly once, in the connect response.
- A grep for the token field across responses and logs found no
  leak; an existing test asserts the token is never in any response.
- Webhooks are verified with HMAC `X-Hub-Signature-256`, are
  idempotent by `X-GitHub-Delivery`, and duplicates are ignored
  (tested: bad signature → 400, nothing stored).

### 4. Gemini API key — PASS
- Read only from the `GEMINI_API_KEY` environment variable, sent
  only as the `x-goog-api-key` header in `apps/sprints/planner.py`.
- Never hardcoded, never in a frontend response, never logged —
  the planner logs only the exception type when Gemini is
  unavailable, never the key or the request body.
- No real Gemini call has been made from this codebase yet (no key
  in this environment); the AI path is verified with mocked
  responses only. Demo it with a real key before claiming it works.

### 5. CORS — PASS
- `CORS_ALLOWED_ORIGINS` comes from the `FRONTEND_URL` env var
  only (default `http://localhost:3000`). The Render config sets it
  to the real Vercel URL. `*` is never used.

### 6. Input validation — PASS
- Backend: DRF serializers on every write endpoint; dependency
  cycles rejected (400), one-active-sprint rule returns 400 (not
  500), sprint plan duration validated (1–90 days).
- Frontend: React Hook Form + Zod mirrors the backend rules; the
  backend is still the authority — the frontend never trusts its
  own checks.

### 7. Error handling — PASS
- All API errors use one shape (`{"error": {"code", "message",
  "details": {}}}`) via `apps/common/exceptions.py`.
- Unhandled errors return a generic 500 with no stack trace when
  `DEBUG=False` (now the default — see below). Validation errors
  return field messages only, never internals.

### 8. Secrets in the repo — PASS
- Grep of all tracked files for token/key patterns (`ghp_…`,
  `AIza…`, `sk-…`) found no real secrets — only false positives
  (e.g. "risk-configuration" containing "sk-").
- The only credential in the repo is the **demo seed password**
  `DemoPass123!`, which is labelled "demo only" in the READMEs and
  the seed command. Change it (or delete the seed users) before
  any production use.
- `.env` is gitignored; only `.env.example` (placeholders) is
  tracked. No `.env`, `db.sqlite3`, `node_modules`, `.next` or
  report PDFs are tracked (verified with `git ls-files`).

## Fixed in Phase 6

1. **Rate limiting (was missing).** No throttling existed at all.
   Added `AnonRateThrottle` / `UserRateThrottle` /
   `ScopedRateThrottle` with env-configurable rates, and a stricter
   `login` (60/min) / `register` (20/min) scope on the auth views.
   Tested: after 3 failed logins at a 3/min test rate, the 4th
   returns 429. (Implementation note: DRF binds rates to the
   throttle classes at import time, so the test patches the class
   attribute — see the test's comment.)
2. **DEBUG defaulted to True.** Changed the default to `False`;
   local development sets `DEBUG=True` in `backend/.env`. Added
   `SECURE_PROXY_SSL_HEADER` and secure session/CSRF cookies
   outside DEBUG for the Render deploy.
3. **N+1 queries.** Project progress ran 6 COUNT queries (now 1
   aggregate); sprint progress ran 3–5 (now 1 via `task_counts()`);
   the risk engine fetched one user per developer (now 1 query).
   Each is pinned by a bounded-query test in
   `apps/intelligence/tests_performance.py`.
4. **Production serving.** Added `gunicorn` + `whitenoise` and a
   public `GET /api/v1/health/` endpoint (200, no auth, no data)
   for Render's health check. `collectstatic` verified locally
   (163 files).

## Known trade-offs (documented, not hidden)

- **JWTs in localStorage.** The frontend stores tokens in
  `localStorage` (documented in `frontend/README.md`). httpOnly
  cookies would be safer against XSS; the backend issues Simple
  JWT bearer tokens, so this is the trade-off the project accepted.
  Tokens are never logged.
- **Fernet key dev fallback.** Deriving the GitHub token key from
  `SECRET_KEY` is convenient for local development; production
  must set a real `GITHUB_TOKEN_KEY` (Render generates one).
- **No Celery.** PDF reports generate synchronously and GitHub
  sync is on-demand + webhooks only. Documented in `docs/api.md`.

## Still open (not fixed in Phase 6)

- No automated dependency-vulnerability scan was run
  (`pip-audit` / `npm audit`); run both before the demo and record
  the result here.
- No penetration test. The permission tests above cover the API
  systematically, but nobody has tried to break the deployed app
  from the outside yet.
- PostgreSQL behaviour is still untested locally (no Postgres in
  the build machine). The first real Postgres test is the Render
  deploy — see `docs/deployment.md`, Part 1 step 5.
- Email is console-backend by default; no SMTP has been configured
  or tested, so no real email has been sent.
