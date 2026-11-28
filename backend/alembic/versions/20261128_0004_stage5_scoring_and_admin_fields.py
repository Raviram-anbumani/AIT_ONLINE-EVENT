"""stage5_scoring_and_admin_fields

Revision ID: 20261128_0004
Revises: 20261128_0003
Create Date: 2026-11-28 14:40:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.db.types import UTCDateTime

# revision identifiers, used by Alembic.
revision: str = "20261128_0004"
down_revision: Union[str, Sequence[str], None] = "20261128_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. ScoringConfig versioning metadata + explicit completion_bonus opt-in flag
    with op.batch_alter_table("scoring_configs", recreate="auto") as batch_op:
        batch_op.add_column(
            sa.Column(
                "completion_bonus_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch_op.add_column(
            sa.Column("activated_at", UTCDateTime(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("created_by_admin_id", sa.String(length=36), nullable=True)
        )
        batch_op.add_column(
            sa.Column("activated_by_admin_id", sa.String(length=36), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_scoring_configs_created_by_admin",
            "admins",
            ["created_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_scoring_configs_activated_by_admin",
            "admins",
            ["activated_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # 2. Challenge creator tracking
    with op.batch_alter_table("challenges", recreate="auto") as batch_op:
        batch_op.add_column(
            sa.Column("created_by_admin_id", sa.String(length=36), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_challenges_created_by_admin",
            "admins",
            ["created_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # 3. PointTransaction optional competition_day attribution + check constraint
    with op.batch_alter_table("point_transactions", recreate="auto") as batch_op:
        batch_op.add_column(
            sa.Column("competition_day", sa.Integer(), nullable=True)
        )
        batch_op.create_check_constraint(
            "ck_point_transactions_competition_day",
            "(competition_day IS NULL) OR (competition_day >= 1 AND competition_day <= 30)",
        )

    # 4. Announcements archived status, archival timestamp, and editor tracking
    with op.batch_alter_table("announcements", recreate="auto") as batch_op:
        batch_op.add_column(
            sa.Column("archived_at", UTCDateTime(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("updated_by_admin_id", sa.String(length=36), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_announcements_updated_by_admin",
            "admins",
            ["updated_by_admin_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.drop_constraint("ck_announcements_status", type_="check")
        batch_op.create_check_constraint(
            "ck_announcements_status",
            "status IN ('draft', 'published', 'archived')",
        )


def downgrade() -> None:
    with op.batch_alter_table("announcements", recreate="auto") as batch_op:
        batch_op.drop_constraint("ck_announcements_status", type_="check")
        batch_op.create_check_constraint(
            "ck_announcements_status",
            "status IN ('draft', 'published')",
        )
        batch_op.drop_constraint(
            "fk_announcements_updated_by_admin", type_="foreignkey"
        )
        batch_op.drop_column("updated_by_admin_id")
        batch_op.drop_column("archived_at")

    with op.batch_alter_table("point_transactions", recreate="auto") as batch_op:
        batch_op.drop_constraint(
            "ck_point_transactions_competition_day", type_="check"
        )
        batch_op.drop_column("competition_day")

    with op.batch_alter_table("challenges", recreate="auto") as batch_op:
        batch_op.drop_constraint(
            "fk_challenges_created_by_admin", type_="foreignkey"
        )
        batch_op.drop_column("created_by_admin_id")

    with op.batch_alter_table("scoring_configs", recreate="auto") as batch_op:
        batch_op.drop_constraint(
            "fk_scoring_configs_activated_by_admin", type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_scoring_configs_created_by_admin", type_="foreignkey"
        )
        batch_op.drop_column("activated_by_admin_id")
        batch_op.drop_column("created_by_admin_id")
        batch_op.drop_column("activated_at")
        batch_op.drop_column("completion_bonus_enabled")
