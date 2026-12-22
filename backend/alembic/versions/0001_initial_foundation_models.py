"""Initial foundation models: users, matches, innings, balls.

Revision ID: 0001_foundation
Revises:
Create Date: 2026-12-22

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_foundation"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('user', 'admin')", name="valid_role"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "matches",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("team_a", sa.String(length=100), nullable=False),
        sa.Column("team_b", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("overs_per_innings", sa.Integer(), nullable=False),
        sa.Column("current_innings_number", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('scheduled', 'live', 'completed')",
            name="valid_status",
        ),
        sa.CheckConstraint(
            "overs_per_innings > 0",
            name="positive_overs_per_innings",
        ),
        sa.CheckConstraint(
            "current_innings_number IS NULL OR current_innings_number IN (1, 2)",
            name="valid_current_innings_number",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_matches"),
    )

    op.create_table(
        "innings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("match_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("batting_team", sa.String(length=100), nullable=False),
        sa.Column("bowling_team", sa.String(length=100), nullable=False),
        sa.Column("runs", sa.Integer(), nullable=False),
        sa.Column("wickets", sa.Integer(), nullable=False),
        sa.Column("legal_balls", sa.Integer(), nullable=False),
        sa.Column("is_completed", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("innings_number IN (1, 2)", name="valid_innings_number"),
        sa.CheckConstraint("runs >= 0", name="non_negative_runs"),
        sa.CheckConstraint("wickets >= 0 AND wickets <= 10", name="valid_wickets"),
        sa.CheckConstraint("legal_balls >= 0", name="non_negative_legal_balls"),
        sa.ForeignKeyConstraint(
            ["match_id"],
            ["matches.id"],
            name="fk_innings_match_id_matches",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_innings"),
        sa.UniqueConstraint(
            "match_id",
            "innings_number",
            name="uq_innings_match_id_innings_number",
        ),
    )
    op.create_index("ix_innings_match_id", "innings", ["match_id"], unique=False)

    op.create_table(
        "balls",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("match_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("innings_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("ball_in_over", sa.Integer(), nullable=False),
        sa.Column("runs_off_bat", sa.Integer(), nullable=False),
        sa.Column("extra_runs", sa.Integer(), nullable=False),
        sa.Column("extra_type", sa.String(length=20), nullable=True),
        sa.Column("is_legal", sa.Boolean(), nullable=False),
        sa.Column("is_wicket", sa.Boolean(), nullable=False),
        sa.Column("wicket_type", sa.String(length=40), nullable=True),
        sa.Column("batter_name", sa.String(length=100), nullable=False),
        sa.Column("bowler_name", sa.String(length=100), nullable=False),
        sa.Column("commentary", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("seq > 0", name="positive_seq"),
        sa.CheckConstraint("over_number >= 0", name="non_negative_over_number"),
        sa.CheckConstraint("ball_in_over >= 1", name="positive_ball_in_over"),
        sa.CheckConstraint(
            "runs_off_bat >= 0 AND runs_off_bat <= 6",
            name="valid_runs_off_bat",
        ),
        sa.CheckConstraint("extra_runs >= 0", name="non_negative_extra_runs"),
        sa.CheckConstraint(
            "extra_type IS NULL OR extra_type IN ('wide', 'no_ball', 'bye', 'leg_bye')",
            name="valid_extra_type",
        ),
        sa.ForeignKeyConstraint(
            ["match_id"],
            ["matches.id"],
            name="fk_balls_match_id_matches",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["innings_id"],
            ["innings.id"],
            name="fk_balls_innings_id_innings",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_balls"),
        sa.UniqueConstraint("match_id", "seq", name="uq_balls_match_id_seq"),
    )
    op.create_index("ix_balls_match_id", "balls", ["match_id"], unique=False)
    op.create_index("ix_balls_innings_id", "balls", ["innings_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_balls_innings_id", table_name="balls")
    op.drop_index("ix_balls_match_id", table_name="balls")
    op.drop_table("balls")

    op.drop_index("ix_innings_match_id", table_name="innings")
    op.drop_table("innings")

    op.drop_table("matches")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
