import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow

CODING_SESSION_STATUSES = (
    "READY",
    "ACTIVE",
    "PAUSED",
    "EXITED_UNSUCCESSFUL",
    "COMPLETED_ACCEPTED",
    "ATTEMPTS_EXHAUSTED",
)


class CodingSession(Base):
    __tablename__ = "coding_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ("
            "'READY', 'ACTIVE', 'PAUSED', 'EXITED_UNSUCCESSFUL', "
            "'COMPLETED_ACCEPTED', 'ATTEMPTS_EXHAUSTED'"
            ")",
            name="ck_coding_sessions_status",
        ),
        CheckConstraint(
            "session_number >= 1 AND session_number <= 5",
            name="ck_coding_sessions_session_number_range",
        ),
        CheckConstraint(
            "(status = 'EXITED_UNSUCCESSFUL' AND exit_slot = session_number) "
            "OR (status != 'EXITED_UNSUCCESSFUL' AND exit_slot IS NULL)",
            name="ck_coding_sessions_exit_slot_sync",
        ),
        UniqueConstraint(
            "student_id",
            "challenge_id",
            "session_number",
            name="uq_coding_sessions_student_challenge_num",
        ),
        UniqueConstraint(
            "student_id",
            "challenge_id",
            "exit_slot",
            name="uq_coding_sessions_unique_exit_slot",
        ),
        Index("ix_coding_sessions_student_challenge", "student_id", "challenge_id"),
        Index("ix_coding_sessions_student_status", "student_id", "status"),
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
    challenge_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("challenges.id", ondelete="RESTRICT"),
        nullable=False,
    )
    competition_day: Mapped[int] = mapped_column(Integer, nullable=False)
    session_number: Mapped[int] = mapped_column(Integer, nullable=False)
    exit_slot: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="READY")

    rules_version: Mapped[str] = mapped_column(String(32), nullable=False, default="2026.1")
    rules_accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rules_accepted_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)

    started_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    last_heartbeat_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    last_active_resume_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    ended_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)

    active_duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    away_duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_elapsed_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    fullscreen_exit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    visibility_hidden_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blur_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    current_language: Mapped[str] = mapped_column(String(24), nullable=False, default="python3")
    drafts_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    student = relationship("Student")
    challenge = relationship("Challenge", back_populates="coding_sessions")
    events = relationship(
        "CodingSessionEvent",
        back_populates="session",
        order_by="CodingSessionEvent.event_timestamp.asc()",
        passive_deletes="all",
    )
    submissions = relationship("Submission", back_populates="coding_session")


class CodingSessionEvent(Base):
    __tablename__ = "coding_session_events"
    __table_args__ = (
        Index("ix_coding_session_events_session_ts", "session_id", "event_timestamp"),
        Index("ix_coding_session_events_student", "student_id", "challenge_id"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("coding_sessions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    student_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
    )
    challenge_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("challenges.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    event_timestamp: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    elapsed_seconds_snapshot: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_seconds_snapshot: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    session = relationship("CodingSession", back_populates="events")
