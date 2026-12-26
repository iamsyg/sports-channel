"""Add match cycle numbers for the endlessly running demo.

Revision ID: 0003_demo_cycles
Revises: 0002_user_role_fan
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_demo_cycles"
down_revision: str | None = "0002_user_role_fan"
branch_labels: str | Sequence[str] | None = None
depends_on: str | None = None


def upgrade() -> None:
    with op.batch_alter_table("matches") as batch_op:
        batch_op.add_column(
            sa.Column("current_cycle_number", sa.Integer(), server_default="1", nullable=False)
        )
        batch_op.create_check_constraint(
            "positive_current_cycle_number", "current_cycle_number > 0"
        )

    with op.batch_alter_table("innings") as batch_op:
        batch_op.add_column(
            sa.Column("cycle_number", sa.Integer(), server_default="1", nullable=False)
        )
        batch_op.drop_constraint("uq_innings_match_id_innings_number", type_="unique")
        batch_op.create_unique_constraint(
            "uq_innings_match_cycle_innings_number",
            ["match_id", "cycle_number", "innings_number"],
        )
        batch_op.create_check_constraint("positive_cycle_number", "cycle_number > 0")


def downgrade() -> None:
    repeated_cycle = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT 1 FROM innings GROUP BY match_id, innings_number "
                "HAVING COUNT(*) > 1 LIMIT 1"
            )
        )
        .first()
    )
    if repeated_cycle is not None:
        raise RuntimeError("Cannot downgrade demo cycles while later cycle innings are stored.")

    with op.batch_alter_table("innings") as batch_op:
        batch_op.drop_constraint("positive_cycle_number", type_="check")
        batch_op.drop_constraint("uq_innings_match_cycle_innings_number", type_="unique")
        batch_op.create_unique_constraint(
            "uq_innings_match_id_innings_number",
            ["match_id", "innings_number"],
        )
        batch_op.drop_column("cycle_number")

    with op.batch_alter_table("matches") as batch_op:
        batch_op.drop_constraint("positive_current_cycle_number", type_="check")
        batch_op.drop_column("current_cycle_number")
