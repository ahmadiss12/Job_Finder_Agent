"""add run_id to job_matches

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-20
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "job_matches",
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_job_matches_run_id", "job_matches", ["run_id"])


def downgrade() -> None:
    op.drop_index("ix_job_matches_run_id", table_name="job_matches")
    op.drop_column("job_matches", "run_id")
