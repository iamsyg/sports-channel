"""Add an index for ordered pending commentary queue lookups.

Revision ID: 0010_runtime_indexes
Revises: 0009_match_pause
Create Date: 2026-12-27
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0010_runtime_indexes"
down_revision: str | None = "0009_match_pause"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_ball_commentaries_status_created_match",
        "ball_commentaries",
        ["status", "created_at", "match_id", "ball_seq"],
    )


def downgrade() -> None:
    op.drop_index("ix_ball_commentaries_status_created_match", table_name="ball_commentaries")
