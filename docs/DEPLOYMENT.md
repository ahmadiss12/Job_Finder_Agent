# Deployment runbook

How to run Job Finder Agent — locally in Docker, or live on the internet. Replaces the old CLI's Windows Task Scheduler setup (see `git log` for that history if you need it).

## Architecture

```
Browser → Vercel (Next.js frontend) → Render (FastAPI backend) → Supabase Postgres (pgvector)
                                                                 → Gemini API (embeddings)
                                                                 → SerpAPI / Tavily (search)
```

**Why this combination, specifically**: Render's free web-service tier doesn't expire (it cold-starts after 15 minutes idle, that's the only cost of free). Render's free *Postgres*, on the other hand, expires 30 days after creation — easy to get burned by if you don't separate the two. Supabase's free Postgres has no such expiration (ships pgvector pre-enabled too); it just pauses after a week fully idle, one click in their dashboard to resume. Splitting backend and database across two free tiers avoids the trap entirely. If you'd rather keep one dashboard and don't mind a small fixed cost, Render's own paid Postgres works exactly the same way — swap the connection string and everything below is unchanged.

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

Create your first account — either sign up at http://localhost:3000/signup like any other user, or seed one directly:

```powershell
docker compose exec backend python scripts/create_admin.py you@example.com
```

`create_admin.py` still has a use even with signup live: it's the only way to reset a forgotten password (there's no "forgot password" email flow), and `--password-stdin` lets you script account creation without a browser.

Stop everything: `docker compose down` (add `-v` to also delete the Postgres volume and start clean).

---

## 2. Create the database on Supabase

1. Create a Supabase account at https://supabase.com (GitHub login is fastest) → New project. Pick a strong database password when it asks — this becomes part of `DATABASE_URL`, not something you type in later.
2. Once the project is provisioned, open **Database → Extensions**, search **vector**, and enable it. (Equivalent to running `CREATE EXTENSION vector;` — our migration also runs this automatically on first deploy, so this step is really just a sanity check that it's available.)
3. Go to **Project Settings → Database → Connection string**, "URI" tab. Copy it — it looks like `postgresql://postgres:[password]@db.xxxxx.supabase.co:5432/postgres`. You'll paste this into Render in step 3, changing only the scheme (see below).

## 3. Deploy the backend to Render

1. Create a Render account at https://render.com (GitHub login is fastest).
2. **New → Web Service** → connect this GitHub repo → **root directory: `backend`**. Render detects the `Dockerfile` automatically — leave "Runtime" as Docker.
3. Pick the **Free** instance type (fine for personal use; it cold-starts after ~15 min idle, which just means the first request after a break takes a few extra seconds).
4. Set environment variables (Environment tab):

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | your Supabase connection string from step 2.3, with the scheme changed to `postgresql+psycopg://` (Supabase gives you `postgresql://` — just change the prefix, keep everything after `://` identical) |
   | `GEMINI_API_KEY` | your Gemini key |
   | `JWT_SECRET` | a fresh secret — **do not reuse your local dev one**: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
   | `CORS_ORIGINS` | your Vercel URL once you have it (step 4), comma-separated if more than one |
   | `SERPAPI_API_KEY` / `TAVILY_API_KEY` | optional |
   | `SCHEDULE_ENABLED` | `true` if you want the daily automatic run |

5. Deploy. Render assigns a public URL like `https://job-finder-backend.onrender.com`. Confirm it's alive: `curl https://<your-url>/health` → `{"status":"ok"}`. First request after a cold start can take 30-60s — that's normal on the free tier, not a bug.

## 4. Deploy the frontend to Vercel

1. https://vercel.com → New Project → import this repo, **root directory: `frontend`**. Vercel auto-detects Next.js; no Docker needed here.
2. Environment variable: `NEXT_PUBLIC_API_URL` = your Render backend URL from step 3.5.
3. Deploy. Vercel gives you a URL like `https://job-finder-agent.vercel.app`.
4. Go back to Render and set the backend's `CORS_ORIGINS` to that exact URL, then trigger a manual redeploy (env var changes need a redeploy to take effect).

## 5. Verify the deployed system end to end

```powershell
curl https://<render-backend>/health
```
Then in the browser: open the Vercel URL → sign up for a real account → Preferences (confirm your queries saved) → Run now → watch it complete → check Jobs.

This is the same loop the automated E2E test (`frontend/e2e/`) drives locally — running it once by hand against production is the real acceptance test for a deploy.

## 6. Rotate secrets before going further

The `JWT_SECRET` and the Supabase database password used here should be **distinct** from your local `.env` values — treat local dev credentials as already-leaked once you've typed them into a chat session or a Docker Desktop shell.

## 7. Watch the free-tier clocks

- **Supabase**: free project pauses after ~1 week with zero activity (not deleted — one click to resume from their dashboard). The daily scheduled run, if you turn it on, keeps it active on its own.
- **Render**: free web service spins down after ~15 min idle, cold-starts on the next request. No expiration, no data loss — just latency on the first hit after a gap.
- Neither of these is the "trial runs out and you lose everything" situation Railway's plan puts you in — that's the whole reason for this combination.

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

Both Render and Vercel keep prior deploys one click away from "redeploy" / "promote to production" in their dashboards — faster than a git revert for a bad deploy. For a database migration that needs undoing, `alembic downgrade -1` run against the production `DATABASE_URL`.
