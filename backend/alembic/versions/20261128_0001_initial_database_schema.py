"""initial_database_schema

Revision ID: 20261128_0001
Revises:
Create Date: 2026-11-28 14:05:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime

# revision identifiers, used by Alembic.
revision: str = "20261128_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admins",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=False),
        sa.Column("avatar_color", sa.String(length=16), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.Column("last_login_at", UTCDateTime(), nullable=True),
        sa.CheckConstraint("role IN ('super_admin', 'admin')", name="ck_admins_role"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_admins_email"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index("ix_admins_role_active", "admins", ["role", "is_active"], unique=False)

    op.create_table(
        "students",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("reg_no", sa.String(length=32), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("college", sa.String(length=120), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=False),
        sa.Column("year", sa.String(length=40), nullable=False),
        sa.Column("leetcode_username", sa.String(length=80), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("avatar_color", sa.String(length=16), nullable=False),
        sa.Column(
            "account_status",
            sa.String(length=20),
            server_default="active",
            nullable=False,
        ),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.Column("last_login_at", UTCDateTime(), nullable=True),
        sa.CheckConstraint(
            "account_status IN ('active', 'suspended')",
            name="ck_students_account_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_students_email"),
        sa.UniqueConstraint("reg_no", name="uq_students_reg_no"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index("ix_students_account_status", "students", ["account_status"], unique=False)
    op.create_index(
        "ix_students_leetcode_username", "students", ["leetcode_username"], unique=False
    )

    op.create_table(
        "achievement_definitions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("requirement", sa.String(length=120), nullable=False),
        sa.Column("icon_name", sa.String(length=40), nullable=False),
        sa.Column("accent", sa.String(length=32), nullable=False),
        sa.Column("points_hint", sa.String(length=80), nullable=False),
        sa.Column("metric", sa.String(length=40), nullable=False),
        sa.Column("target", sa.Integer(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "metric IN ('solvedCount', 'longestStreak', 'hardSolved')",
            name="ck_achievement_definitions_metric",
        ),
        sa.CheckConstraint("target >= 1", name="ck_achievement_definitions_target_pos"),
        sa.PrimaryKeyConstraint("id"),
        **MYSQL_TABLE_ARGS,
    )

    op.create_table(
        "competition_settings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("competition_name", sa.String(length=120), nullable=False),
        sa.Column("tagline", sa.String(length=255), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("conclusion_date", sa.Date(), nullable=False),
        sa.Column("winner_announcement_period", sa.String(length=160), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("submission_window_start", sa.Time(), nullable=False),
        sa.Column("submission_window_end", sa.Time(), nullable=False),
        sa.Column("registration_enabled", sa.Boolean(), nullable=False),
        sa.Column("event_status", sa.String(length=20), nullable=False),
        sa.Column("allow_admin_point_adjustments", sa.Boolean(), nullable=False),
        sa.Column("leaderboard_frozen", sa.Boolean(), nullable=False),
        sa.Column("frozen_at", UTCDateTime(), nullable=True),
        sa.Column("frozen_by_admin_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "end_date <= conclusion_date",
            name="ck_competition_settings_conclusion_date",
        ),
        sa.CheckConstraint(
            "start_date <= end_date",
            name="ck_competition_settings_date_range",
        ),
        sa.CheckConstraint(
            "event_status IN ('setup', 'active', 'completed')",
            name="ck_competition_settings_event_status",
        ),
        sa.ForeignKeyConstraint(
            ["frozen_by_admin_id"], ["admins.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        **MYSQL_TABLE_ARGS,
    )

    op.create_table(
        "scoring_configs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("easy_points", sa.Integer(), nullable=False),
        sa.Column("medium_points", sa.Integer(), nullable=False),
        sa.Column("hard_points", sa.Integer(), nullable=False),
        sa.Column("login_points", sa.Integer(), nullable=False),
        sa.Column("completion_bonus", sa.Integer(), nullable=False),
        sa.Column("streak_milestones_json", sa.JSON(), nullable=False),
        sa.Column("time_bonus_intervals_json", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("active_slot", sa.SmallInteger(), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.Column("updated_by_admin_id", sa.String(length=36), nullable=True),
        sa.CheckConstraint(
            "(is_active = 1 AND active_slot = 1) OR (is_active = 0 AND active_slot IS NULL)",
            name="ck_scoring_configs_active_slot_sync",
        ),
        sa.CheckConstraint("completion_bonus >= 0", name="ck_scoring_completion_non_neg"),
        sa.CheckConstraint("easy_points >= 0", name="ck_scoring_easy_non_neg"),
        sa.CheckConstraint("hard_points >= 0", name="ck_scoring_hard_non_neg"),
        sa.CheckConstraint("login_points >= 0", name="ck_scoring_login_non_neg"),
        sa.CheckConstraint("medium_points >= 0", name="ck_scoring_medium_non_neg"),
        sa.ForeignKeyConstraint(
            ["updated_by_admin_id"], ["admins.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("active_slot", name="uq_scoring_configs_single_active"),
        sa.UniqueConstraint("version", name="uq_scoring_configs_version"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_scoring_configs_is_active", "scoring_configs", ["is_active"], unique=False
    )

    op.create_table(
        "challenges",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("day_number", sa.Integer(), nullable=False),
        sa.Column("challenge_date", sa.Date(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("leetcode_number", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=180), nullable=False),
        sa.Column("leetcode_url", sa.String(length=500), nullable=False),
        sa.Column("difficulty", sa.String(length=16), nullable=False),
        sa.Column("topic", sa.String(length=120), nullable=False),
        sa.Column("estimated_time", sa.String(length=40), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("hint", sa.Text(), nullable=False),
        sa.Column(
            "schedule_status",
            sa.String(length=20),
            server_default="scheduled",
            nullable=False,
        ),
        sa.Column("internal_notes", sa.Text(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.Column("updated_by_admin_id", sa.String(length=36), nullable=True),
        sa.CheckConstraint(
            "day_number >= 1 AND day_number <= 30",
            name="ck_challenges_day_number_range",
        ),
        sa.CheckConstraint(
            "difficulty IN ('Easy', 'Medium', 'Hard')",
            name="ck_challenges_difficulty",
        ),
        sa.CheckConstraint(
            "schedule_status IN ('scheduled', 'draft')",
            name="ck_challenges_schedule_status",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_admin_id"], ["admins.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("challenge_date", name="uq_challenges_challenge_date"),
        sa.UniqueConstraint("day_number", name="uq_challenges_day_number"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index("ix_challenges_slug", "challenges", ["slug"], unique=False)
    op.create_index(
        "ix_challenges_status_day",
        "challenges",
        ["schedule_status", "day_number"],
        unique=False,
    )

    op.create_table(
        "announcements",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("scheduled_for", UTCDateTime(), nullable=True),
        sa.Column("published_at", UTCDateTime(), nullable=True),
        sa.Column("created_by_admin_id", sa.String(length=36), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'published')",
            name="ck_announcements_status",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_admin_id"], ["admins.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_announcements_status_published",
        "announcements",
        ["status", "published_at"],
        unique=False,
    )

    op.create_table(
        "submissions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("challenge_id", sa.String(length=36), nullable=False),
        sa.Column("competition_day", sa.Integer(), nullable=False),
        sa.Column("leetcode_username", sa.String(length=80), nullable=False),
        sa.Column("submission_url", sa.String(length=500), nullable=False),
        sa.Column("leetcode_submission_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("accepted_day_lock", sa.Integer(), nullable=True),
        sa.Column("submitted_at", UTCDateTime(), nullable=False),
        sa.Column("within_window", sa.Boolean(), nullable=False),
        sa.Column("window_override_approved", sa.Boolean(), nullable=False),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("reviewed_at", UTCDateTime(), nullable=True),
        sa.Column("reviewed_by_admin_id", sa.String(length=36), nullable=True),
        sa.Column("reviewer_note", sa.Text(), nullable=True),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("awarded_difficulty_points", sa.Integer(), nullable=False),
        sa.Column("awarded_time_bonus", sa.Integer(), nullable=False),
        sa.Column("scoring_config_version", sa.Integer(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "(status = 'accepted' AND accepted_day_lock = competition_day) "
            "OR (status != 'accepted' AND accepted_day_lock IS NULL)",
            name="ck_submissions_accepted_day_lock_sync",
        ),
        sa.CheckConstraint("attempt_number >= 1", name="ck_submissions_attempt_number"),
        sa.CheckConstraint(
            "competition_day >= 1 AND competition_day <= 30",
            name="ck_submissions_competition_day",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected')",
            name="ck_submissions_status",
        ),
        sa.ForeignKeyConstraint(
            ["challenge_id"], ["challenges.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_admin_id"], ["admins.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["scoring_config_version"], ["scoring_configs.version"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "leetcode_submission_id", name="uq_submissions_leetcode_submission_id"
        ),
        sa.UniqueConstraint(
            "student_id",
            "accepted_day_lock",
            name="uq_submissions_one_accepted_per_day",
        ),
        sa.UniqueConstraint(
            "student_id",
            "competition_day",
            "attempt_number",
            name="uq_submissions_student_day_attempt",
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_submissions_challenge_status",
        "submissions",
        ["challenge_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_submissions_status_day",
        "submissions",
        ["status", "competition_day"],
        unique=False,
    )
    op.create_index(
        "ix_submissions_student_day",
        "submissions",
        ["student_id", "competition_day"],
        unique=False,
    )
    op.create_index(
        "ix_submissions_submitted_at", "submissions", ["submitted_at"], unique=False
    )

    op.create_table(
        "daily_logins",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("competition_day", sa.Integer(), nullable=False),
        sa.Column("logged_in_at", UTCDateTime(), nullable=False),
        sa.Column("awarded_points", sa.Integer(), nullable=False),
        sa.Column("scoring_config_version", sa.Integer(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint("awarded_points >= 0", name="ck_daily_logins_awarded_points"),
        sa.CheckConstraint(
            "competition_day >= 1 AND competition_day <= 30",
            name="ck_daily_logins_competition_day",
        ),
        sa.ForeignKeyConstraint(
            ["scoring_config_version"], ["scoring_configs.version"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id", "competition_day", name="uq_daily_logins_student_day"
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_daily_logins_day", "daily_logins", ["competition_day"], unique=False
    )

    op.create_table(
        "streak_milestone_awards",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("milestone_days", sa.Integer(), nullable=False),
        sa.Column("awarded_points", sa.Integer(), nullable=False),
        sa.Column("scoring_config_version", sa.Integer(), nullable=True),
        sa.Column("awarded_at", UTCDateTime(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint("milestone_days >= 1", name="ck_streak_milestone_days"),
        sa.CheckConstraint("awarded_points >= 0", name="ck_streak_milestone_points"),
        sa.ForeignKeyConstraint(
            ["scoring_config_version"], ["scoring_configs.version"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id",
            "milestone_days",
            name="uq_streak_milestone_awards_student_milestone",
        ),
        **MYSQL_TABLE_ARGS,
    )

    op.create_table(
        "point_transactions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("related_submission_id", sa.String(length=36), nullable=True),
        sa.Column("related_event_id", sa.String(length=64), nullable=True),
        sa.Column("transaction_type", sa.String(length=32), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column("scoring_config_version", sa.Integer(), nullable=True),
        sa.Column("related_admin_id", sa.String(length=36), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "transaction_type IN ("
            "'challenge_difficulty', "
            "'time_bonus', "
            "'daily_login', "
            "'streak_bonus', "
            "'completion_bonus', "
            "'manual_adjustment', "
            "'reversal', "
            "'correction'"
            ")",
            name="ck_point_transactions_type",
        ),
        sa.ForeignKeyConstraint(
            ["related_admin_id"], ["admins.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["related_submission_id"], ["submissions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["scoring_config_version"], ["scoring_configs.version"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "idempotency_key", name="uq_point_transactions_idempotency_key"
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_point_transactions_student_created",
        "point_transactions",
        ["student_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_point_transactions_type",
        "point_transactions",
        ["transaction_type"],
        unique=False,
    )

    op.create_table(
        "point_adjustments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("admin_id", sa.String(length=36), nullable=False),
        sa.Column("point_transaction_id", sa.String(length=36), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("previous_points", sa.Integer(), nullable=False),
        sa.Column("new_points", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint("amount != 0", name="ck_point_adjustments_non_zero"),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["point_transaction_id"], ["point_transactions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "point_transaction_id", name="uq_point_adjustments_point_transaction_id"
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_point_adjustments_admin_id",
        "point_adjustments",
        ["admin_id"],
        unique=False,
    )
    op.create_index(
        "ix_point_adjustments_student_created",
        "point_adjustments",
        ["student_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "student_achievements",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("badge_id", sa.String(length=64), nullable=False),
        sa.Column("unlocked_at", UTCDateTime(), nullable=False),
        sa.Column("seen", sa.Boolean(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["badge_id"], ["achievement_definitions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id",
            "badge_id",
            name="uq_student_achievements_student_badge",
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_student_achievements_student_seen",
        "student_achievements",
        ["student_id", "seen"],
        unique=False,
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("link", sa.String(length=255), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("announcement_id", sa.String(length=36), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["announcement_id"], ["announcements.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id",
            "announcement_id",
            name="uq_notifications_student_announcement",
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_notifications_student_read_created",
        "notifications",
        ["student_id", "is_read", "created_at"],
        unique=False,
    )

    op.create_table(
        "student_activities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("detail", sa.String(length=500), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_student_activities_student_created",
        "student_activities",
        ["student_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "leaderboard_snapshots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("competition_day", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("rank_position", sa.Integer(), nullable=False),
        sa.Column("total_points", sa.Integer(), nullable=False),
        sa.Column("solved_count", sa.Integer(), nullable=False),
        sa.Column("time_bonus_points", sa.Integer(), nullable=False),
        sa.Column("longest_streak", sa.Integer(), nullable=False),
        sa.Column("earliest_accepted_at", UTCDateTime(), nullable=True),
        sa.Column("is_final", sa.Boolean(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("snapshot_created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "competition_day >= 1 AND competition_day <= 31",
            name="ck_leaderboard_snapshots_competition_day",
        ),
        sa.CheckConstraint(
            "rank_position >= 1", name="ck_leaderboard_snapshots_rank_pos"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "competition_day",
            "student_id",
            "is_final",
            name="uq_leaderboard_snapshots_day_student_final",
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_leaderboard_snapshots_day_final_rank",
        "leaderboard_snapshots",
        ["competition_day", "is_final", "rank_position"],
        unique=False,
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("admin_id", sa.String(length=36), nullable=True),
        sa.Column("admin_name", sa.String(length=120), nullable=False),
        sa.Column("admin_role", sa.String(length=40), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("module", sa.String(length=64), nullable=False),
        sa.Column("affected_record", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"], unique=False)
    op.create_index("ix_audit_logs_admin_id", "audit_logs", ["admin_id"], unique=False)
    op.create_index(
        "ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False
    )
    op.create_index("ix_audit_logs_module", "audit_logs", ["module"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_module", table_name="audit_logs")
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_admin_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_action", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index(
        "ix_leaderboard_snapshots_day_final_rank", table_name="leaderboard_snapshots"
    )
    op.drop_table("leaderboard_snapshots")

    op.drop_index(
        "ix_student_activities_student_created", table_name="student_activities"
    )
    op.drop_table("student_activities")

    op.drop_index("ix_notifications_student_read_created", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index(
        "ix_student_achievements_student_seen", table_name="student_achievements"
    )
    op.drop_table("student_achievements")

    op.drop_index(
        "ix_point_adjustments_student_created", table_name="point_adjustments"
    )
    op.drop_index("ix_point_adjustments_admin_id", table_name="point_adjustments")
    op.drop_table("point_adjustments")

    op.drop_index("ix_point_transactions_type", table_name="point_transactions")
    op.drop_index(
        "ix_point_transactions_student_created", table_name="point_transactions"
    )
    op.drop_table("point_transactions")

    op.drop_table("streak_milestone_awards")

    op.drop_index("ix_daily_logins_day", table_name="daily_logins")
    op.drop_table("daily_logins")

    op.drop_index("ix_submissions_submitted_at", table_name="submissions")
    op.drop_index("ix_submissions_student_day", table_name="submissions")
    op.drop_index("ix_submissions_status_day", table_name="submissions")
    op.drop_index("ix_submissions_challenge_status", table_name="submissions")
    op.drop_table("submissions")

    op.drop_index("ix_announcements_status_published", table_name="announcements")
    op.drop_table("announcements")

    op.drop_index("ix_challenges_status_day", table_name="challenges")
    op.drop_index("ix_challenges_slug", table_name="challenges")
    op.drop_table("challenges")

    op.drop_index("ix_scoring_configs_is_active", table_name="scoring_configs")
    op.drop_table("scoring_configs")

    op.drop_table("competition_settings")
    op.drop_table("achievement_definitions")

    op.drop_index("ix_students_leetcode_username", table_name="students")
    op.drop_index("ix_students_account_status", table_name="students")
    op.drop_table("students")

    op.drop_index("ix_admins_role_active", table_name="admins")
    op.drop_table("admins")
