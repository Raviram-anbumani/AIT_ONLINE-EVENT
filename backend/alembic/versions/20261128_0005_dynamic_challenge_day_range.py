"""Allow dynamic challenge day_number up to 366 days

Revision ID: 20261128_0005
Revises: 20261128_0004
Create Date: 2026-11-28 21:50:00.000000

"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261128_0005"
down_revision: Union[str, Sequence[str], None] = "20261128_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("challenges") as batch_op:
        batch_op.drop_constraint("ck_challenges_day_number_range", type_="check")
        batch_op.create_check_constraint(
            "ck_challenges_day_number_range",
            "day_number >= 1 AND day_number <= 366",
        )


def downgrade() -> None:
    with op.batch_alter_table("challenges") as batch_op:
        batch_op.drop_constraint("ck_challenges_day_number_range", type_="check")
        batch_op.create_check_constraint(
            "ck_challenges_day_number_range",
            "day_number >= 1 AND day_number <= 30",
        )
