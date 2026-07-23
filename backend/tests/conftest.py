"""Test setup.

Points the whole app at a separate `job_finder_test` database *before* any app
module is imported, so nothing in this suite ever touches your real dev data.
The test database's name is derived from backend/.env's DATABASE_URL — the
password is read at runtime and never duplicated into a tracked file.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))


def _read_env_var(name: str) -> str:
    env_path = BACKEND_DIR / ".env"
    if not env_path.exists():
        raise RuntimeError("backend/.env not found — copy .env.example and fill it in first.")

    for line in env_path.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{name}="):
            return line.split("=", 1)[1].strip()

    raise RuntimeError(f"{name} not set in backend/.env")


if "DATABASE_URL" in os.environ:
    # CI sets this directly, pointed at its own throwaway Postgres service —
    # there's no backend/.env file in that environment to read.
    _TEST_DATABASE_URL = os.environ["DATABASE_URL"]
else:
    _base_database_url = _read_env_var("DATABASE_URL")
    _TEST_DATABASE_URL = _base_database_url.rsplit("/", 1)[0] + "/job_finder_test"
    os.environ["DATABASE_URL"] = _TEST_DATABASE_URL

os.environ.setdefault("JWT_SECRET", "local-test-secret-not-for-production-use-only-32b")
os.environ.setdefault("GEMINI_API_KEY", "unused-in-tests-embeddings-are-mocked")

import psycopg  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.agent.types import JobPost, SearchResult  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db.models import User  # noqa: E402


def _create_test_database() -> None:
    parsed = urlparse(_TEST_DATABASE_URL.replace("postgresql+psycopg://", "postgresql://"))
    admin_dsn = (
        f"postgresql://{parsed.username}:{parsed.password}@"
        f"{parsed.hostname}:{parsed.port or 5432}/postgres"
    )
    dbname = parsed.path.lstrip("/")

    with psycopg.connect(admin_dsn, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
        if cur.fetchone() is None:
            cur.execute(f'CREATE DATABASE "{dbname}"')


def _run_migrations() -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = _TEST_DATABASE_URL
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"alembic upgrade head failed:\n{result.stdout}\n{result.stderr}")


@pytest.fixture(scope="session")
def _test_database():
    _create_test_database()
    _run_migrations()


@pytest.fixture()
def _clean_tables(_test_database):
    """Truncate every app table before each test that touches the DB — real
    commits (not a rolled-back transaction) so the background-task code under
    test, which opens its own session, sees what earlier setup steps wrote."""
    from app.db.session import engine as test_engine

    with test_engine.begin() as conn:
        conn.execute(
            text("TRUNCATE TABLE job_matches, runs, jobs, preferences, users RESTART IDENTITY CASCADE")
        )
    yield


@pytest.fixture()
def db_session(_clean_tables):
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(_clean_tables):
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def make_user(db_session):
    def _make(email: str = "tester@example.com", password: str = "test-password-123"):
        user = User(email=email.lower(), password_hash=hash_password(password))
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user, password

    return _make


@pytest.fixture()
def auth_headers(make_user):
    user, _ = make_user()
    token = create_access_token(user.id)
    return {"Authorization": f"Bearer {token}"}, user


@pytest.fixture()
def fake_job() -> JobPost:
    return JobPost(
        title="Junior Python Developer",
        company="Acme",
        location="Remote",
        description="Build Python APIs with FastAPI and SQL.",
        apply_url="https://example.com/jobs/python-dev",
        source="example.com",
        salary="Not listed",
        requirements=["Python", "SQL", "FastAPI"],
    )


@pytest.fixture()
def unit_vector() -> list[float]:
    """A valid unit vector (norm 1), so mocked cosine similarity lands exactly
    on 1.0 instead of an out-of-range value a non-normalized mock would give."""
    return [1.0] + [0.0] * 767


@pytest.fixture()
def mock_agent_pipeline(monkeypatch, unit_vector):
    """Stub the external calls a run makes (search, scrape, two embedding calls, and
    the generation call) so tests never hit the network or the real Gemini API. The
    default generation mock echoes the job title so a test can tell the AI summary
    apart from the deterministic template reasons; a test can re-patch it to raise."""

    def _apply(jobs: list[JobPost]):
        monkeypatch.setattr(
            "app.agent.runner.search_web",
            lambda query, max_results=3: [SearchResult(title="fake", url=jobs[0].apply_url, snippet="")],
        )
        monkeypatch.setattr("app.agent.runner.scrape_jobs_from_page", lambda url, **kw: list(jobs))
        monkeypatch.setattr("app.agent.runner.embed_query", lambda text: list(unit_vector))
        monkeypatch.setattr(
            "app.agent.runner.embed_documents", lambda texts: [list(unit_vector) for _ in texts]
        )
        monkeypatch.setattr(
            "app.agent.runner.generate_match_explanation",
            lambda post, preferences: f"This role fits because it matches your interest in {post.title}.",
        )

    return _apply


@pytest.fixture()
def set_default_preferences(client):
    def _apply(headers: dict, **overrides):
        payload = {
            "titles": ["Junior Python Developer"],
            "locations": ["Remote"],
            "required_skills": ["python", "sql"],
            "nice_to_have_skills": ["fastapi"],
            "avoid_keywords": ["senior"],
            "search_queries": ["junior python developer remote"],
            "seed_urls": [],
            "minimum_score": 50,
            "email_to": None,
            "email_subject": "Top Matches",
        }
        payload.update(overrides)
        response = client.put("/preferences", headers=headers, json=payload)
        response.raise_for_status()
        return response.json()

    return _apply
