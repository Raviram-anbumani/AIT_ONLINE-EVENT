"""Add coding active-time bonus tiers, problem pool/import history, and safely clear active challenge schedule

Revision ID: 20261201_0007
Revises: 20261201_0006
Create Date: 2026-12-01 14:00:00.000000

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime
from app.db.validators import DEFAULT_CODING_TIME_BONUS_TIERS

revision: str = "20261201_0007"
down_revision: Union[str, Sequence[str], None] = "20261201_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "excel_import_batches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("admin_id", sa.String(length=36), nullable=True),
        sa.Column("admin_name", sa.String(length=120), nullable=False),
        sa.Column("total_non_empty_rows", sa.Integer(), nullable=False),
        sa.Column("valid_rows_count", sa.Integer(), nullable=False),
        sa.Column("assigned_count", sa.Integer(), nullable=False),
        sa.Column("pooled_count", sa.Integer(), nullable=False),
        sa.Column("replaced_count", sa.Integer(), nullable=False),
        sa.Column("skipped_conflicts_count", sa.Integer(), nullable=False),
        sa.Column("skipped_invalid_count", sa.Integer(), nullable=False),
        sa.Column("missing_slots_remaining", sa.Integer(), nullable=False),
        sa.Column("summary_message", sa.Text(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_excel_import_batches_created_at",
        "excel_import_batches",
        ["created_at"],
        unique=False,
    )

    with op.batch_alter_table("challenges") as batch_op:
        batch_op.drop_constraint("ck_challenges_day_number_range", type_="check")
        batch_op.drop_constraint("ck_challenges_schedule_status", type_="check")
        batch_op.alter_column(
            "day_number",
            existing_type=sa.Integer(),
            nullable=True,
        )
        batch_op.alter_column(
            "challenge_date",
            existing_type=sa.Date(),
            nullable=True,
        )
        batch_op.alter_column(
            "leetcode_number",
            existing_type=sa.Integer(),
            nullable=False,
            server_default="0",
        )
        batch_op.add_column(sa.Column("pool_order", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("import_batch_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("archived_at", UTCDateTime(), nullable=True))
        batch_op.create_index(
            "ix_challenges_pool_order",
            ["schedule_status", "pool_order"],
            unique=False,
        )
        batch_op.create_check_constraint(
            "ck_challenges_day_number_range",
            "(day_number IS NULL AND challenge_date IS NULL) OR "
            "(day_number >= 1 AND day_number <= 366 AND challenge_date IS NOT NULL)",
        )
        batch_op.create_check_constraint(
            "ck_challenges_schedule_status",
            "schedule_status IN ('scheduled', 'draft', 'pool', 'archived')",
        )

    # Archive challenges referenced by historical submissions or coding sessions
    # (preserving FK integrity), and delete unreferenced sample challenges so day slots start clean.
    conn = op.get_bind()
    conn.execute(
        sa.text(
            """
            UPDATE challenges
            SET schedule_status = 'archived',
                day_number = NULL,
                challenge_date = NULL,
                archived_at = CURRENT_TIMESTAMP
            WHERE id IN (SELECT DISTINCT challenge_id FROM submissions)
               OR id IN (SELECT DISTINCT challenge_id FROM coding_sessions)
            """
        )
    )
    conn.execute(
        sa.text(
            """
            DELETE FROM challenges
            WHERE schedule_status != 'archived'
              AND id NOT IN (SELECT DISTINCT challenge_id FROM submissions)
              AND id NOT IN (SELECT DISTINCT challenge_id FROM coding_sessions)
            """
        )
    )

    with op.batch_alter_table("scoring_configs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "coding_time_bonus_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )
        batch_op.add_column(
            sa.Column("coding_time_bonus_tiers_json", sa.JSON(), nullable=True)
        )

    conn.execute(
        sa.text(
            "UPDATE scoring_configs SET coding_time_bonus_tiers_json = :tiers_json "
            "WHERE coding_time_bonus_tiers_json IS NULL"
        ),
        {"tiers_json": json.dumps(DEFAULT_CODING_TIME_BONUS_TIERS)},
    )

    with op.batch_alter_table("scoring_configs") as batch_op:
        batch_op.alter_column(
            "coding_time_bonus_tiers_json",
            existing_type=sa.JSON(),
            nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("scoring_configs") as batch_op:
        batch_op.drop_column("coding_time_bonus_tiers_json")
        batch_op.drop_column("coding_time_bonus_enabled")

    with op.batch_alter_table("challenges") as batch_op:
        batch_op.drop_constraint("ck_challenges_schedule_status", type_="check")
        batch_op.drop_constraint("ck_challenges_day_number_range", type_="check")
        batch_op.drop_index("ix_challenges_pool_order")
        batch_op.drop_column("archived_at")
        batch_op.drop_column("import_batch_id")
        batch_op.drop_column("pool_order")
        batch_op.alter_column(
            "challenge_date",
            existing_type=sa.Date(),
            nullable=False,
        )
        batch_op.alter_column(
            "day_number",
            existing_type=sa.Integer(),
            nullable=False,
        )
        batch_op.create_check_constraint(
            "ck_challenges_day_number_range",
            "day_number >= 1 AND day_number <= 366",
        )
        batch_op.create_check_constraint(
            "ck_challenges_schedule_status",
            "schedule_status IN ('scheduled', 'draft')",
        )

    op.drop_index("ix_excel_import_batches_created_at", table_name="excel_import_batches")
    op.drop_table("excel_import_batches")
