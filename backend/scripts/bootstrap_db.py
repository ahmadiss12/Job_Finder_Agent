"""Create the app database if it doesn't exist yet, using DATABASE_URL from .env.

Run once, after pgvector is installed into the Postgres server and backend/.env
is filled in. Never prints the password.
"""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg

from app.core.config import settings


def main() -> None:
    parsed = urlparse(settings.database_url.replace("postgresql+psycopg://", "postgresql://"))
    target_db = parsed.path.lstrip("/")
    admin_dsn = f"postgresql://{parsed.username}:{parsed.password}@{parsed.hostname}:{parsed.port or 5432}/postgres"

    with psycopg.connect(admin_dsn, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target_db,))
        if cur.fetchone():
            print(f"Database '{target_db}' already exists.")
        else:
            cur.execute(f'CREATE DATABASE "{target_db}"')
            print(f"Created database '{target_db}'.")


if __name__ == "__main__":
    main()
