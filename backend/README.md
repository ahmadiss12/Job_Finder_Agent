# Backend (Phase 2 scaffold)

FastAPI + PostgreSQL/pgvector service that will replace the CLI agent in the repo root. Routes and the ported agent logic land in Phase 3 — this scaffold currently holds the Phase 2 design deliverables: the schema (`app/db/models.py`), the API contract types (`app/api/schemas.py`), and the initial migration (`alembic/versions/0001_initial_schema.py`).

## Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` with a real `DATABASE_URL` (must point at a Postgres with the `vector` extension installed — e.g. `postgres:16-bookworm` with `pgvector/pgvector:pg16` locally) and a `GEMINI_API_KEY`.

## Run the migration

```powershell
alembic upgrade head
```

This creates the `vector` extension and the five tables: `users`, `preferences`, `jobs`, `job_matches`, `runs`.
