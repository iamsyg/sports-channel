"""Update users.role check constraint from 'user' to 'fan'.

Revision ID: 0002_user_role_fan
Revises: 0001_foundation
Create Date: 2026-12-23

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_user_role_fan"
down_revision: str | None = "0001_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE users SET role = 'fan' WHERE role = 'user'")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("valid_role", type_="check")
        batch_op.create_check_constraint("valid_role", "role IN ('fan', 'admin')")


def downgrade() -> None:
    op.execute("UPDATE users SET role = 'user' WHERE role = 'fan'")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("valid_role", type_="check")
        batch_op.create_check_constraint("valid_role", "role IN ('user', 'admin')")
