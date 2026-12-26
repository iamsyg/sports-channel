"""Add prediction cycle identity for over locking.

Revision ID: 0005_prediction_locking
Revises: 0004_predictions
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_prediction_locking"
down_revision: str | None = "0004_predictions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("predictions") as batch_op:
        batch_op.add_column(
            sa.Column("cycle_number", sa.Integer(), server_default="1", nullable=False)
        )
        batch_op.drop_constraint("uq_prediction_user_match_over", type_="unique")
        batch_op.create_unique_constraint(
            "uq_prediction_user_match_cycle_over",
            ["user_id", "match_id", "cycle_number", "innings", "over"],
        )
        batch_op.create_check_constraint("positive_cycle_number", "cycle_number > 0")


def downgrade() -> None:
    with op.batch_alter_table("predictions") as batch_op:
        batch_op.drop_constraint("positive_cycle_number", type_="check")
        batch_op.drop_constraint("uq_prediction_user_match_cycle_over", type_="unique")
        batch_op.create_unique_constraint(
            "uq_prediction_user_match_over", ["user_id", "match_id", "innings", "over"]
        )
        batch_op.drop_column("cycle_number")
