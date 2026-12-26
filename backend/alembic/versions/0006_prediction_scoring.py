"""Store prediction outcomes and points.

Revision ID: 0006_prediction_scoring
Revises: 0005_prediction_locking
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_prediction_scoring"
down_revision: str | None = "0005_prediction_locking"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("predictions") as batch_op:
        batch_op.add_column(sa.Column("actual_runs", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("actual_bucket", sa.String(length=5), nullable=True))
        batch_op.add_column(sa.Column("points", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("scored_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_check_constraint(
            "non_negative_actual_runs", "actual_runs IS NULL OR actual_runs >= 0"
        )
        batch_op.create_check_constraint(
            "valid_actual_bucket",
            "actual_bucket IS NULL OR actual_bucket IN ('0-5', '6-10', '11+')",
        )
        batch_op.create_check_constraint(
            "valid_prediction_points", "points IS NULL OR points IN (0, 3, 10)"
        )
        batch_op.create_check_constraint(
            "consistent_scored_outcome",
            "(scored_at IS NULL AND actual_runs IS NULL AND actual_bucket IS NULL AND points IS NULL) "
            "OR (scored_at IS NOT NULL AND actual_runs IS NOT NULL AND actual_bucket IS NOT NULL AND points IS NOT NULL)",
        )


def downgrade() -> None:
    with op.batch_alter_table("predictions") as batch_op:
        batch_op.drop_constraint("consistent_scored_outcome", type_="check")
        batch_op.drop_constraint("valid_prediction_points", type_="check")
        batch_op.drop_constraint("valid_actual_bucket", type_="check")
        batch_op.drop_constraint("non_negative_actual_runs", type_="check")
        batch_op.drop_column("scored_at")
        batch_op.drop_column("points")
        batch_op.drop_column("actual_bucket")
        batch_op.drop_column("actual_runs")
