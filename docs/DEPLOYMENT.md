# Deployment runbook

How to run Job Finder Agent — locally in Docker, or live on the internet. Replaces the old CLI's Windows Task Scheduler setup (see `git log` for that history if you need it).

## Architecture

```
Browser → Vercel (Next.js frontend) → Railway (FastAPI backend) → Railway Postgres (pgvector)
                                                                  → Gemini API (embeddings)
                                                                  → SerpAPI / Tavily (search)
```

One Postgres instance plays two roles: relational store (`users`, `preferences`, `jobs`, `job_matches`, `runs`) and vector store (`jobs.embedding`, pgvector's `<=>` operator, an HNSW index). No separate vector database.

---

## 1. Run it locally with Docker

Fastest way to run the whole stack the same way it runs in production — same images, same Postgres, no Python venv or `npm install` on your machine.

```powershell
copy .env.example .env
```

Fill in `.env`:
- `POSTGRES_PASSWORD` — anything, this is a local-only database
- `GEMINI_API_KEY` — from https://aistudio.google.com/apikey
- `JWT_SECRET` — generate one: `python -c "import secrets; print(secrets.token_urlsafe(48))"`
- `SERPAPI_API_KEY` / `TAVILY_API_KEY` — optional but recommended; without either, search falls back to scraping DuckDuckGo's HTML, which it may block

```powershell
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend docs: http://localhost:8123/docs → **8000** inside the container, published on host port 8000 (`http://localhost:8000/docs`)
- The backend runs its own migrations on startup (`alembic upgrade head` is baked into the container's start command) — no separate migration step.

Create your first account (there's no signup form by design — see Phase 1's scope decision):

```powershell
docker compose exec backend python scripts/create_admin.py you@example.com
```

Stop everything: `docker compose down` (add `-v` to also delete the Postgres volume and start clean).

---

## 2. Deploy the backend + database to Railway

1. Create a Railway account at https://railway.app (GitHub login is the fastest path) and a new project.
2. **Add the database first**: New → Database → search the template gallery for **"pgvector"** (Railway hosts a `pgvector/pgvector` template) — do not use the plain Postgres template, it won't have the extension. If you'd rather use a bare Postgres, you can still install `CREATE EXTENSION vector` on some managed providers (Neon and Supabase both ship pgvector by default) — swap `DATABASE_URL` accordingly.
3. **Add the backend service**: New → GitHub repo → point at this repo, **root directory: `backend`**. Railway detects the `Dockerfile` automatically.
4. Set environment variables on the backend service (Settings → Variables):

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | Railway's Postgres connection string, with `postgresql+psycopg://` as the scheme (Railway gives you `postgresql://` — just change the prefix) |
   | `GEMINI_API_KEY` | your Gemini key |
   | `JWT_SECRET` | a fresh secret — **do not reuse your local dev one** |
   | `CORS_ORIGINS` | your Vercel URL once you have it (step 3), comma-separated if more than one |
   | `SERPAPI_API_KEY` / `TAVILY_API_KEY` | optional |
   | `SCHEDULE_ENABLED` | `true` if you want the daily automatic run |

5. Railway assigns a public URL like `https://job-finder-backend-production.up.railway.app`. Confirm it's alive: `curl https://<your-url>/health` → `{"status":"ok"}`.
6. Create your account against the deployed database — either open a Railway shell on the backend service and run `python scripts/create_admin.py you@example.com`, or run it locally with `DATABASE_URL` temporarily pointed at Railway's Postgres.

## 3. Deploy the frontend to Vercel

1. https://vercel.com → New Project → import this repo, **root directory: `frontend`**. Vercel auto-detects Next.js; no Docker needed here.
2. Environment variable: `NEXT_PUBLIC_API_URL` = your Railway backend URL from step 2.5.
3. Deploy. Vercel gives you a URL like `https://job-finder-agent.vercel.app`.
4. Go back to Railway and set the backend's `CORS_ORIGINS` to that exact URL, then redeploy the backend (env var changes need a redeploy to take effect).

## 4. Verify the deployed system end to end

```powershell
curl https://<railway-backend>/health
```
Then in the browser: open the Vercel URL → sign in with the account from step 2.6 → Preferences (confirm your queries saved) → Run now → watch it complete → check Jobs.

This is the same loop the automated E2E test (`frontend/e2e/`) drives locally — running it once by hand against production is the real acceptance test for a deploy.

## 5. Rotate secrets before going further

The `JWT_SECRET` and `DATABASE_URL` password used here should be **distinct** from your local `.env` values — treat local dev credentials as already-leaked once you've typed them into a chat session or a Docker Desktop shell.

---

## Environment variable reference

| Variable | Where | Required | Notes |
|---|---|---|---|
| `DATABASE_URL` | backend | yes | `postgresql+psycopg://user:pass@host:5432/dbname` |
| `GEMINI_API_KEY` | backend | yes for semantic ranking | runs still complete with keyword-only scoring if missing |
| `EMBEDDING_DIMENSIONS` | backend | no | default `768`, must match the `jobs.embedding` column — changing it after data exists needs a new migration |
| `JWT_SECRET` | backend | yes | 32+ random bytes; `secrets.token_urlsafe(48)` |
| `CORS_ORIGINS` | backend | yes | comma-separated frontend origin(s) |
| `SCHEDULE_ENABLED` / `SCHEDULE_HOUR` | backend | no | daily automatic run for every user, replaces Task Scheduler |
| `SERPAPI_API_KEY` / `TAVILY_API_KEY` | backend | no | search falls back to DuckDuckGo HTML scraping, which may get blocked |
| `SMTP_*` | backend | no | email report per run; skipped silently if unset |
| `NEXT_PUBLIC_API_URL` | frontend | yes | baked in at **build** time — changing it means redeploying, not just restarting |

## Rolling back

Both Railway and Vercel keep prior deploys one click away from "promote to production" in their dashboards — faster than a git revert for a bad deploy. For a database migration that needs undoing, `alembic downgrade -1` run against the production `DATABASE_URL`.
