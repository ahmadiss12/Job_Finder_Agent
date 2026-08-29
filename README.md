# Job Finder Agent

An AI agent that searches the web, scrapes job listings, scores them against your preferences (keyword rules blended with Gemini embeddings via pgvector), remembers what it's already shown you, and reports the rest.

Two systems live in this repo:

- **`backend/` + `frontend/`** — the current system: a FastAPI service with a Postgres/pgvector-backed multi-user schema, and a Next.js dashboard. This is what you should run.
- **`main.py` and the other root-level `.py` files** — the original single-user CLI prototype this was rebuilt from. Every piece of its logic (search, scraping, scoring, email) was ported into `backend/app/agent/` during the rebuild; these files are kept only for history and are no longer the recommended way to run the agent.

## Run it

**Locally with Docker** (fastest, matches production):
```powershell
copy .env.example .env
# fill in .env — see docs/DEPLOYMENT.md
docker compose up --build
```
Frontend at http://localhost:3000, backend docs at http://localhost:8000/docs.

**Locally without Docker**, for active development — see [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

**Live on the internet** (Render + Supabase + Vercel) — see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), which also replaces the old Windows Task Scheduler instructions with `SCHEDULE_ENABLED` (the backend schedules its own daily run — no external scheduler needed).

## How it works

```
Next.js dashboard → FastAPI backend → Postgres (users, preferences, jobs, job_matches, runs)
                                     → Postgres/pgvector (job embeddings, semantic search)
                                     → Gemini API (embeddings)
                                     → SerpAPI / Tavily / DuckDuckGo (search)
```

- **`jobs`** is a shared catalog — a listing is scraped once and scored separately for every user via **`job_matches`**.
- Final score = `0.6 × keyword score + 0.4 × semantic similarity`. An avoid-keyword match is a hard veto regardless of similarity.
- Every run reports a plain-English summary (`runs.message`) — a run that finds nothing explains why, instead of showing silent zeros.

Full build history and design decisions: `docs/` in this repo.
