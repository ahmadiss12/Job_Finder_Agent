# Backend

FastAPI + PostgreSQL/pgvector service behind the Job Finder Agent dashboard. It searches the web for jobs, scrapes listings, ranks them per user, and explains the matches.

One Postgres instance does double duty: relational store (`users`, `preferences`, `jobs`, `job_matches`, `runs`) and vector store (`jobs.embedding`, queried with pgvector's `<=>`). No separate vector database.

## The RAG pipeline

| Stage | Where |
|---|---|
| Embedding | `app/agent/embeddings.py` — Gemini `embed_content`, 768 dimensions |
| Vector storage | `jobs.embedding`, a pgvector column with an HNSW index |
| Retrieval | pgvector cosine similarity — per-run in `app/agent/runner.py`, catalog-wide in `app/api/routes/jobs.py` |
| Augmentation | `app/agent/semantic.py` builds the job document and preference profile |
| Generation | `app/agent/generation.py` — Gemini `generate_content` writes one grounded sentence per match into `job_matches.ai_summary` |

Both Gemini calls degrade gracefully. If embeddings are unavailable the run falls back to keyword-only scoring; if generation is unavailable the deterministic `reasons` stand alone. Neither failure fails a run.

Generation is capped by `GENERATION_MAX_PER_RUN` and only runs for jobs that clear the user's `minimum_score`, so spend stays bounded no matter how many jobs match.

## Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env`:

- `DATABASE_URL` — must point at a Postgres with the `vector` extension available (locally, `pgvector/pgvector:pg16`)
- `GEMINI_API_KEY` — from https://aistudio.google.com/apikey; used for both embeddings and generation
- `JWT_SECRET` — generate one: `python -c "import secrets; print(secrets.token_urlsafe(48))"`
- `SERPAPI_API_KEY` / `TAVILY_API_KEY` — optional, but without either, web search falls back to scraping DuckDuckGo's HTML, which is unreliable from datacenter IPs
- `CORS_ORIGIN_REGEX` — optional; matches origins in addition to the exact `CORS_ORIGINS` list, so ephemeral preview deployments don't need listing by hand

## Migrations

```powershell
alembic upgrade head
```

Creates the `vector` extension and the five tables. The Docker image runs this automatically on container start, so deployments don't need a separate migration step.

## Run it

```powershell
python -m uvicorn app.main:app --reload --port 8123
```

API docs at http://localhost:8123/docs.

## Tests

```powershell
python -m pytest -q
```

The suite runs against a real disposable Postgres (`job_finder_test`, created and migrated automatically), never your dev data. External calls — web search, scraping, and both Gemini calls — are mocked, so tests need no API keys and no network.
