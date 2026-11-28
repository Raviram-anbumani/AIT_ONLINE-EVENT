"""add_auth_sessions

Revision ID: 20261128_0002
Revises: 20261128_0001
Create Date: 2026-11-28 14:15:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime

# revision identifiers, used by Alembic.
revision: str = "20261128_0002"
down_revision: Union[str, Sequence[str], None] = "20261128_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("family_id", sa.String(length=36), nullable=False),
        sa.Column("parent_session_id", sa.String(length=36), nullable=True),
        sa.Column("account_type", sa.String(length=16), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=True),
        sa.Column("admin_id", sa.String(length=36), nullable=True),
        sa.Column("refresh_token_hash", sa.String(length=128), nullable=False),
        sa.Column("remember_me", sa.Boolean(), nullable=False),
        sa.Column("device_label", sa.String(length=160), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("expires_at", UTCDateTime(), nullable=False),
        sa.Column("last_used_at", UTCDateTime(), nullable=True),
        sa.Column("rotated_at", UTCDateTime(), nullable=True),
        sa.Column("revoked_at", UTCDateTime(), nullable=True),
        sa.Column("revoked_reason", sa.String(length=120), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "(account_type = 'student' AND student_id IS NOT NULL AND admin_id IS NULL) "
            "OR (account_type = 'admin' AND admin_id IS NOT NULL AND student_id IS NULL)",
            name="ck_auth_sessions_account_owner",
        ),
        sa.CheckConstraint(
            "account_type IN ('student', 'admin')",
            name="ck_auth_sessions_account_type",
        ),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["parent_session_id"], ["auth_sessions.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "refresh_token_hash", name="uq_auth_sessions_refresh_token_hash"
        ),
        **MYSQL_TABLE_ARGS,
    )
    op.create_index(
        "ix_auth_sessions_admin_active",
        "auth_sessions",
        ["admin_id", "revoked_at"],
        unique=False,
    )
    op.create_index(
        "ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"], unique=False
    )
    op.create_index(
        "ix_auth_sessions_family_id", "auth_sessions", ["family_id"], unique=False
    )
    op.create_index(
        "ix_auth_sessions_student_active",
        "auth_sessions",
        ["student_id", "revoked_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_auth_sessions_student_active", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_family_id", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_expires_at", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_admin_active", table_name="auth_sessions")
    op.drop_table("auth_sessions")
