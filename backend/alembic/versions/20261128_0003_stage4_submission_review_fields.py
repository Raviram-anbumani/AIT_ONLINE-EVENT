"""stage4_submission_review_fields

Revision ID: 20261128_0003
Revises: 20261128_0002
Create Date: 2026-11-28 14:30:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20261128_0003"
down_revision: Union[str, Sequence[str], None] = "20261128_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "submissions",
        sa.Column("rejection_reason", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_submissions_status_submitted_at",
        "submissions",
        ["status", "submitted_at"],
        unique=False,
    )
    op.create_index(
        "ix_submissions_student_submitted_at",
        "submissions",
        ["student_id", "submitted_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_submissions_student_submitted_at", table_name="submissions")
    op.drop_index("ix_submissions_status_submitted_at", table_name="submissions")
    op.drop_column("submissions", "rejection_reason")
