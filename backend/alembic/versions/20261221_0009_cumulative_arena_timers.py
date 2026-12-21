"""Add cumulative exit_modal_seconds and total_time_seconds columns to submissions."""

from alembic import op
import sqlalchemy as sa

revision = "20261221_0009"
down_revision = "20261204_0008"
branch_labels = None
depends_on = None


def _has_column(table_name: str, column_name: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return column_name in {col["name"] for col in inspector.get_columns(table_name)}


def upgrade() -> None:
    if not _has_column("submissions", "exit_modal_seconds"):
        op.add_column(
            "submissions",
            sa.Column(
                "exit_modal_seconds",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
        )
    if not _has_column("submissions", "total_time_seconds"):
        op.add_column(
            "submissions",
            sa.Column(
                "total_time_seconds",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
        )


def downgrade() -> None:
    if _has_column("submissions", "total_time_seconds"):
        op.drop_column("submissions", "total_time_seconds")
    if _has_column("submissions", "exit_modal_seconds"):
        op.drop_column("submissions", "exit_modal_seconds")
