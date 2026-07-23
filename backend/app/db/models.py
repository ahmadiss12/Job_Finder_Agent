from __future__ import annotations

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, ForeignKey, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.db.base import Base

EMBEDDING_DIM = settings.embedding_dimensions


def _uuid_pk() -> Mapped[uuid.UUID]:
    """Server-side default too (pgcrypto's gen_random_uuid()) so raw SQL / non-ORM
    inserts still get an id, not just inserts made through SQLAlchemy."""
    return mapped_column(
        PgUUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    preferences: Mapped["Preferences"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    job_matches: Mapped[list["JobMatch"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    runs: Mapped[list["Run"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Preferences(Base):
    __tablename__ = "preferences"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    titles: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    locations: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    required_skills: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    nice_to_have_skills: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    avoid_keywords: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    search_queries: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    seed_urls: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)

    minimum_score: Mapped[int] = mapped_column(default=50)
    email_to: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_subject: Mapped[str] = mapped_column(String(255), default="Top New Job Matches Today")

    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship(back_populates="preferences")


class Job(Base):
    """Shared catalog — one scraped listing serves every user, scored per-user in JobMatch."""

    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    job_key: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False)

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    company: Mapped[str] = mapped_column(String(300), nullable=False)
    location: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    salary: Mapped[str] = mapped_column(String(120), default="Not listed")
    requirements: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    apply_url: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(120), default="")

    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)

    first_scraped_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    matches: Mapped[list["JobMatch"]] = relationship(back_populates="job", cascade="all, delete-orphan")


class JobMatch(Base):
    """Per-user score + seen-status for a job — what jobs_memory.json used to hold directly."""

    __tablename__ = "job_matches"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_job_matches_user_job"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("runs.id", ondelete="SET NULL"), nullable=True
    )

    keyword_score: Mapped[int] = mapped_column(default=0)
    semantic_score: Mapped[float] = mapped_column(default=0.0)
    final_score: Mapped[int] = mapped_column(default=0)
    reasons: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    # The RAG-generated sentence (Phase 8). Kept separate from `reasons` on purpose:
    # the deterministic scoring stays independently auditable whether or not
    # generation ran, and the UI labels this distinctly as AI-written. Nullable —
    # a job the model didn't (or couldn't) summarize simply has no summary.
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    first_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship(back_populates="job_matches")
    job: Mapped["Job"] = relationship(back_populates="matches")


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    status: Mapped[str] = mapped_column(String(20), default="running")
    triggered_by: Mapped[str] = mapped_column(String(20), default="manual")

    scraped_count: Mapped[int] = mapped_column(default=0)
    new_count: Mapped[int] = mapped_column(default=0)
    matched_count: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)

    user: Mapped["User"] = relationship(back_populates="runs")
