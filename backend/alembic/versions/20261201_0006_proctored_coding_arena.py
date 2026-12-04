"""Add proctored coding arena sessions, events, challenge formats, and code submission fields

Revision ID: 20261201_0006
Revises: 20261128_0005
Create Date: 2026-12-01 12:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime

revision: str = "20261201_0006"
down_revision: Union[str, Sequence[str], None] = "20261128_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("competition_settings") as batch_op:
        batch_op.add_column(
            sa.Column("supported_languages_json", sa.JSON(), nullable=True)
        )

    with op.batch_alter_table("challenges") as batch_op:
        batch_op.add_column(
            sa.Column(
                "input_format",
                sa.Text(),
                nullable=False,
                server_default="",
            )
        )
        batch_op.add_column(
            sa.Column(
                "output_format",
                sa.Text(),
                nullable=False,
                server_default="",
            )
        )
        batch_op.add_column(sa.Column("examples_json", sa.JSON(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "constraints_text",
                sa.Text(),
                nullable=False,
                server_default="",
            )
        )
        batch_op.add_column(
            sa.Column("supported_languages_json", sa.JSON(), nullable=True)
        )
        batch_op.add_column(sa.Column("starter_code_json", sa.JSON(), nullable=True))

    op.create_table(
        "coding_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("challenge_id", sa.String(length=36), nullable=False),
        sa.Column("competition_day", sa.Integer(), nullable=False),
        sa.Column("session_number", sa.Integer(), nullable=False),
        sa.Column("exit_slot", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("rules_version", sa.String(length=32), nullable=False),
        sa.Column("rules_accepted", sa.Boolean(), nullable=False),
        sa.Column("rules_accepted_at", UTCDateTime(), nullable=True),
        sa.Column("started_at", UTCDateTime(), nullable=True),
        sa.Column("last_heartbeat_at", UTCDateTime(), nullable=True),
        sa.Column("last_active_resume_at", UTCDateTime(), nullable=True),
        sa.Column("ended_at", UTCDateTime(), nullable=True),
        sa.Column("active_duration_seconds", sa.Integer(), nullable=False),
        sa.Column("away_duration_seconds", sa.Integer(), nullable=False),
        sa.Column("total_elapsed_seconds", sa.Integer(), nullable=False),
        sa.Column("fullscreen_exit_count", sa.Integer(), nullable=False),
        sa.Column("visibility_hidden_count", sa.Integer(), nullable=False),
        sa.Column("blur_count", sa.Integer(), nullable=False),
        sa.Column("current_language", sa.String(length=24), nullable=False),
        sa.Column("drafts_json", sa.JSON(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ("
            "'READY', 'ACTIVE', 'PAUSED', 'EXITED_UNSUCCESSFUL', "
            "'COMPLETED_ACCEPTED', 'ATTEMPTS_EXHAUSTED'"
            ")",
            name="ck_coding_sessions_status",
        ),
        sa.CheckConstraint(
            "session_number >= 1 AND session_number <= 5",
            name="ck_coding_sessions_session_number_range",
        ),
        sa.CheckConstraint(
            "(status = 'EXITED_UNSUCCESSFUL' AND exit_slot = session_number) "
            "OR (status != 'EXITED_UNSUCCESSFUL' AND exit_slot IS NULL)",
            name="ck_coding_sessions_exit_slot_sync",
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["challenge_id"], ["challenges.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id",
            "challenge_id",
            "session_number",
            name="uq_coding_sessions_student_challenge_num",
        ),
        sa.UniqueConstraint(
            "student_id",
            "challenge_id",
            "exit_slot",
            name="uq_coding_sessions_unique_exit_slot",
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_coding_sessions_student_challenge",
        "coding_sessions",
        ["student_id", "challenge_id"],
        unique=False,
    )
    op.create_index(
        "ix_coding_sessions_student_status",
        "coding_sessions",
        ["student_id", "status"],
        unique=False,
    )

    op.create_table(
        "coding_session_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("session_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("challenge_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("event_timestamp", UTCDateTime(), nullable=False),
        sa.Column("elapsed_seconds_snapshot", sa.Integer(), nullable=False),
        sa.Column("active_seconds_snapshot", sa.Integer(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"], ["coding_sessions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["challenge_id"], ["challenges.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_coding_session_events_session_ts",
        "coding_session_events",
        ["session_id", "event_timestamp"],
        unique=False,
    )
    op.create_index(
        "ix_coding_session_events_student",
        "coding_session_events",
        ["student_id", "challenge_id"],
        unique=False,
    )

    with op.batch_alter_table("submissions") as batch_op:
        batch_op.alter_column(
            "submission_url",
            existing_type=sa.String(length=500),
            nullable=True,
        )
        batch_op.add_column(
            sa.Column(
                "submission_mode",
                sa.String(length=24),
                nullable=False,
                server_default="leetcode_url",
            )
        )
        batch_op.add_column(
            sa.Column("coding_session_id", sa.String(length=36), nullable=True)
        )
        batch_op.add_column(
            sa.Column("programming_language", sa.String(length=24), nullable=True)
        )
        batch_op.add_column(sa.Column("source_code", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("idempotency_key", sa.String(length=128), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "active_solving_seconds",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )
        batch_op.add_column(
            sa.Column(
                "elapsed_seconds_at_submit",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )
        batch_op.add_column(
            sa.Column(
                "exit_count_at_submit",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )
        batch_op.create_check_constraint(
            "ck_submissions_mode",
            "submission_mode IN ('leetcode_url', 'coding_arena')",
        )
        batch_op.create_unique_constraint(
            "uq_submissions_idempotency_key", ["idempotency_key"]
        )
        batch_op.create_foreign_key(
            "fk_submissions_coding_session_id",
            "coding_sessions",
            ["coding_session_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("submissions") as batch_op:
        batch_op.drop_constraint("fk_submissions_coding_session_id", type_="foreignkey")
        batch_op.drop_constraint("uq_submissions_idempotency_key", type_="unique")
        batch_op.drop_constraint("ck_submissions_mode", type_="check")
        batch_op.drop_column("exit_count_at_submit")
        batch_op.drop_column("elapsed_seconds_at_submit")
        batch_op.drop_column("active_solving_seconds")
        batch_op.drop_column("idempotency_key")
        batch_op.drop_column("source_code")
        batch_op.drop_column("programming_language")
        batch_op.drop_column("coding_session_id")
        batch_op.drop_column("submission_mode")
        batch_op.alter_column(
            "submission_url",
            existing_type=sa.String(length=500),
            nullable=False,
        )

    op.drop_index("ix_coding_session_events_student", table_name="coding_session_events")
    op.drop_index("ix_coding_session_events_session_ts", table_name="coding_session_events")
    op.drop_table("coding_session_events")

    op.drop_index("ix_coding_sessions_student_status", table_name="coding_sessions")
    op.drop_index("ix_coding_sessions_student_challenge", table_name="coding_sessions")
    op.drop_table("coding_sessions")

    with op.batch_alter_table("challenges") as batch_op:
        batch_op.drop_column("starter_code_json")
        batch_op.drop_column("supported_languages_json")
        batch_op.drop_column("constraints_text")
        batch_op.drop_column("examples_json")
        batch_op.drop_column("output_format")
        batch_op.drop_column("input_format")

    with op.batch_alter_table("competition_settings") as batch_op:
        batch_op.drop_column("supported_languages_json")
