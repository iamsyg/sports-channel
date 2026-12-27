"""Add error_message and error_status_code to ball_commentaries.

Revision ID: 0011_commentary_error
Revises: 0010_runtime_indexes
Create Date: 2026-12-27

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011_commentary_error"
down_revision: str | None = "0010_runtime_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("ball_commentaries", sa.Column("error_message", sa.Text(), nullable=True))
    op.add_column(
        "ball_commentaries",
        sa.Column("error_status_code", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("ball_commentaries", "error_status_code")
    op.drop_column("ball_commentaries", "error_message")
