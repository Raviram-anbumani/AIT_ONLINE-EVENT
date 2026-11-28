import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class LeaderboardSnapshot(Base):
    __tablename__ = "leaderboard_snapshots"
    __table_args__ = (
        CheckConstraint(
            "competition_day >= 1 AND competition_day <= 31",
            name="ck_leaderboard_snapshots_competition_day",
        ),
        CheckConstraint("rank_position >= 1", name="ck_leaderboard_snapshots_rank_pos"),
        UniqueConstraint(
            "competition_day",
            "student_id",
            "is_final",
            name="uq_leaderboard_snapshots_day_student_final",
        ),
        Index(
            "ix_leaderboard_snapshots_day_final_rank",
            "competition_day",
            "is_final",
            "rank_position",
        ),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    competition_day: Mapped[int] = mapped_column(Integer, nullable=False)
    student_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
    )
    rank_position: Mapped[int] = mapped_column(Integer, nullable=False)
    total_points: Mapped[int] = mapped_column(Integer, nullable=False)
    solved_count: Mapped[int] = mapped_column(Integer, nullable=False)
    time_bonus_points: Mapped[int] = mapped_column(Integer, nullable=False)
    longest_streak: Mapped[int] = mapped_column(Integer, nullable=False)
    earliest_accepted_at: Mapped[UTCDateTime | None] = mapped_column(
        UTCDateTime, nullable=True
    )
    is_final: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    snapshot_created_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow
    )

    student = relationship("Student", back_populates="leaderboard_snapshots")
