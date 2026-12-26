"""Add persistent match pause state.

Revision ID: 0009_match_pause
Revises: 0008_ball_commentary
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009_match_pause"
down_revision: str | None = "0008_ball_commentary"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "matches",
        sa.Column("is_paused", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("matches", "is_paused")
