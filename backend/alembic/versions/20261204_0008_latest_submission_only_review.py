"""Support latest-submission-only admin review with immutable superseded history

Revision ID: 20261204_0008
Revises: 20261201_0007
Create Date: 2026-12-04 14:12:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261204_0008"
down_revision: Union[str, Sequence[str], None] = "20261201_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("submissions") as batch_op:
        batch_op.drop_constraint("ck_submissions_status", type_="check")
        batch_op.add_column(
            sa.Column(
                "is_latest",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )
        batch_op.add_column(
            sa.Column("superseded_by_id", sa.String(length=36), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_submissions_superseded_by_id",
            "submissions",
            ["superseded_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_submissions_student_day_latest",
            ["student_id", "competition_day", "is_latest"],
            unique=False,
        )
        batch_op.create_check_constraint(
            "ck_submissions_status",
            "status IN ('pending', 'accepted', 'rejected', 'superseded')",
        )

    # Backfill existing rows cleanly: only the latest attempt_number per (student_id, competition_day)
    # remains is_latest=True; any earlier pending rows become 'superseded'.
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT id, student_id, competition_day, attempt_number, status "
            "FROM submissions "
            "ORDER BY student_id ASC, competition_day ASC, attempt_number ASC"
        )
    ).fetchall()
    grouped: dict[tuple[str, int], list[tuple[str, str]]] = {}
    for row_id, stu_id, day_num, _att, st in rows:
        grouped.setdefault((stu_id, int(day_num)), []).append((row_id, st))

    for versions in grouped.values():
        if len(versions) <= 1:
            continue
        newest_id, _ = versions[-1]
        for older_id, older_status in versions[:-1]:
            if older_status == "pending":
                conn.execute(
                    sa.text(
                        "UPDATE submissions "
                        "SET status = 'superseded', is_latest = 0, superseded_by_id = :newest "
                        "WHERE id = :older"
                    ),
                    {"newest": newest_id, "older": older_id},
                )
            else:
                conn.execute(
                    sa.text(
                        "UPDATE submissions "
                        "SET is_latest = 0 "
                        "WHERE id = :older"
                    ),
                    {"older": older_id},
                )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "UPDATE submissions SET status = 'rejected' WHERE status = 'superseded'"
        )
    )
    with op.batch_alter_table("submissions") as batch_op:
        batch_op.drop_constraint("ck_submissions_status", type_="check")
        batch_op.drop_index("ix_submissions_student_day_latest")
        batch_op.drop_constraint("fk_submissions_superseded_by_id", type_="foreignkey")
        batch_op.drop_column("superseded_by_id")
        batch_op.drop_column("is_latest")
        batch_op.create_check_constraint(
            "ck_submissions_status",
            "status IN ('pending', 'accepted', 'rejected')",
        )
