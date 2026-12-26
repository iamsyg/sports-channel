"""Store asynchronous commentary for each persisted ball.

Revision ID: 0008_ball_commentary
Revises: 0007_chat_messages
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_ball_commentary"
down_revision: str | None = "0007_chat_messages"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ball_commentaries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_id", sa.Uuid(), nullable=False),
        sa.Column("ball_seq", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("ball_seq > 0", name="ck_ball_commentaries_positive_ball_seq"),
        sa.CheckConstraint(
            "status IN ('pending', 'generating', 'complete', 'failed')",
            name="ck_ball_commentaries_valid_status",
        ),
        sa.CheckConstraint(
            "(status = 'complete' AND text IS NOT NULL) OR "
            "(status != 'complete' AND text IS NULL)",
            name="ck_ball_commentaries_valid_text_for_status",
        ),
        sa.ForeignKeyConstraint(
            ["match_id", "ball_seq"],
            ["balls.match_id", "balls.seq"],
            name="fk_ball_commentaries_match_ball",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ball_commentaries"),
        sa.UniqueConstraint("match_id", "ball_seq", name="uq_ball_commentaries_match_seq"),
    )


def downgrade() -> None:
    op.drop_table("ball_commentaries")
