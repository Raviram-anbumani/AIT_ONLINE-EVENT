import uuid
from datetime import date, time

from sqlalchemy import JSON, Boolean, CheckConstraint, Date, ForeignKey, String, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class CompetitionSettings(Base):
    __tablename__ = "competition_settings"
    __table_args__ = (
        CheckConstraint(
            "event_status IN ('setup', 'active', 'completed')",
            name="ck_competition_settings_event_status",
        ),
        CheckConstraint("start_date <= end_date", name="ck_competition_settings_date_range"),
        CheckConstraint(
            "end_date <= conclusion_date",
            name="ck_competition_settings_conclusion_date",
        ),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    competition_name: Mapped[str] = mapped_column(String(120), nullable=False)
    tagline: Mapped[str] = mapped_column(String(255), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    conclusion_date: Mapped[date] = mapped_column(Date, nullable=False)
    winner_announcement_period: Mapped[str] = mapped_column(String(160), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    submission_window_start: Mapped[time] = mapped_column(Time, nullable=False)
    submission_window_end: Mapped[time] = mapped_column(Time, nullable=False)
    registration_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    event_status: Mapped[str] = mapped_column(String(20), nullable=False, default="setup")
    allow_admin_point_adjustments: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    leaderboard_frozen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    frozen_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    frozen_by_admin_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="SET NULL"),
        nullable=True,
    )
    supported_languages_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    frozen_by_admin = relationship("Admin", back_populates="frozen_competitions")
