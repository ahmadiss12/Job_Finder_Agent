"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-07-19
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EMBEDDING_DIM = 768


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")  # gen_random_uuid()

    op.create_table(
        "users",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "preferences",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("titles", postgresql.ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("locations", postgresql.ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("required_skills", postgresql.ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("nice_to_have_skills", postgresql.ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("avoid_keywords", postgresql.ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("search_queries", postgresql.ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("seed_urls", postgresql.ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("minimum_score", sa.Integer, server_default="50", nullable=False),
        sa.Column("email_to", sa.String(255), nullable=True),
        sa.Column(
            "email_subject", sa.String(255), server_default="Top New Job Matches Today", nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "jobs",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column("job_key", sa.String(16), nullable=False, unique=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("company", sa.String(300), nullable=False),
        sa.Column("location", sa.String(300), server_default="", nullable=False),
        sa.Column("description", sa.Text, server_default="", nullable=False),
        sa.Column("salary", sa.String(120), server_default="Not listed", nullable=False),
        sa.Column("requirements", postgresql.ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("apply_url", sa.Text, nullable=False),
        sa.Column("source", sa.String(120), server_default="", nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=True),
        sa.Column("first_scraped_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_jobs_job_key", "jobs", ["job_key"])

    op.create_table(
        "job_matches",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("keyword_score", sa.Integer, server_default="0", nullable=False),
        sa.Column("semantic_score", sa.Float, server_default="0", nullable=False),
        sa.Column("final_score", sa.Integer, server_default="0", nullable=False),
        sa.Column("reasons", postgresql.ARRAY(sa.Text), server_default="{}", nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "job_id", name="uq_job_matches_user_job"),
    )

    op.create_table(
        "runs",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("status", sa.String(20), server_default="running", nullable=False),
        sa.Column("triggered_by", sa.String(20), server_default="manual", nullable=False),
        sa.Column("scraped_count", sa.Integer, server_default="0", nullable=False),
        sa.Column("new_count", sa.Integer, server_default="0", nullable=False),
        sa.Column("matched_count", sa.Integer, server_default="0", nullable=False),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("runs")
    op.drop_table("job_matches")
    op.drop_table("jobs")
    op.drop_table("preferences")
    op.drop_table("users")
    op.execute("DROP EXTENSION IF EXISTS pgcrypto")
    op.execute("DROP EXTENSION IF EXISTS vector")
