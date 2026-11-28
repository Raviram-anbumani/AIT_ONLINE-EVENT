import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class DailyLogin(Base):
    __tablename__ = "daily_logins"
    __table_args__ = (
        CheckConstraint(
            "competition_day >= 1 AND competition_day <= 30",
            name="ck_daily_logins_competition_day",
        ),
        CheckConstraint("awarded_points >= 0", name="ck_daily_logins_awarded_points"),
        UniqueConstraint("student_id", "competition_day", name="uq_daily_logins_student_day"),
        Index("ix_daily_logins_day", "competition_day"),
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
    competition_day: Mapped[int] = mapped_column(Integer, nullable=False)
    logged_in_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False)
    awarded_points: Mapped[int] = mapped_column(Integer, nullable=False)
    scoring_config_version: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("scoring_configs.version", ondelete="SET NULL"),
        nullable=True,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    student = relationship("Student", back_populates="daily_logins")
    scoring_config = relationship(
        "ScoringConfig",
        back_populates="daily_logins",
        foreign_keys=[scoring_config_version],
    )
