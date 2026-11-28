import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class StreakMilestoneAward(Base):
    __tablename__ = "streak_milestone_awards"
    __table_args__ = (
        CheckConstraint("milestone_days >= 1", name="ck_streak_milestone_days"),
        CheckConstraint("awarded_points >= 0", name="ck_streak_milestone_points"),
        UniqueConstraint(
            "student_id",
            "milestone_days",
            name="uq_streak_milestone_awards_student_milestone",
        ),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    student_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
    )
    milestone_days: Mapped[int] = mapped_column(Integer, nullable=False)
    awarded_points: Mapped[int] = mapped_column(Integer, nullable=False)
    scoring_config_version: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("scoring_configs.version", ondelete="SET NULL"),
        nullable=True,
    )
    awarded_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    student = relationship("Student", back_populates="streak_milestone_awards")
    scoring_config = relationship(
        "ScoringConfig",
        back_populates="streak_milestone_awards",
        foreign_keys=[scoring_config_version],
    )
