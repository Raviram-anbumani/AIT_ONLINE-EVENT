import uuid
from datetime import date

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class Challenge(Base):
    __tablename__ = "challenges"
    __table_args__ = (
        CheckConstraint(
            "(day_number IS NULL AND challenge_date IS NULL) OR "
            "(day_number >= 1 AND day_number <= 366 AND challenge_date IS NOT NULL)",
            name="ck_challenges_day_number_range",
        ),
        CheckConstraint(
            "difficulty IN ('Easy', 'Medium', 'Hard')",
            name="ck_challenges_difficulty",
        ),
        CheckConstraint(
            "schedule_status IN ('scheduled', 'draft', 'pool', 'archived')",
            name="ck_challenges_schedule_status",
        ),
        UniqueConstraint("day_number", name="uq_challenges_day_number"),
        UniqueConstraint("challenge_date", name="uq_challenges_challenge_date"),
        Index("ix_challenges_slug", "slug"),
        Index("ix_challenges_status_day", "schedule_status", "day_number"),
        Index("ix_challenges_pool_order", "schedule_status", "pool_order"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    day_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    challenge_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    pool_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    import_batch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    archived_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    leetcode_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    slug: Mapped[str] = mapped_column(String(180), nullable=False)
    leetcode_url: Mapped[str] = mapped_column(String(500), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    estimated_time: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    hint: Mapped[str] = mapped_column(Text, nullable=False)
    input_format: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    output_format: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    examples_json: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    constraints_text: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    supported_languages_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    starter_code_json: Mapped[dict[str, str] | None] = mapped_column(JSON, nullable=True)
    schedule_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="scheduled", server_default="scheduled"
    )
    internal_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )
    created_by_admin_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_by_admin_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_by_admin = relationship(
        "Admin",
        back_populates="challenges_created",
        foreign_keys=[created_by_admin_id],
    )
    updated_by_admin = relationship(
        "Admin",
        back_populates="challenges_modified",
        foreign_keys=[updated_by_admin_id],
    )
    submissions = relationship(
        "Submission", back_populates="challenge", passive_deletes="all"
    )
    coding_sessions = relationship(
        "CodingSession", back_populates="challenge", passive_deletes="all"
    )
