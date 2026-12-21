import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'superseded')",
            name="ck_submissions_status",
        ),
        CheckConstraint(
            "competition_day >= 1 AND competition_day <= 30",
            name="ck_submissions_competition_day",
        ),
        CheckConstraint("attempt_number >= 1", name="ck_submissions_attempt_number"),
        CheckConstraint(
            "(status = 'accepted' AND accepted_day_lock = competition_day) "
            "OR (status != 'accepted' AND accepted_day_lock IS NULL)",
            name="ck_submissions_accepted_day_lock_sync",
        ),
        CheckConstraint(
            "submission_mode IN ('leetcode_url', 'coding_arena')",
            name="ck_submissions_mode",
        ),
        UniqueConstraint(
            "student_id",
            "competition_day",
            "attempt_number",
            name="uq_submissions_student_day_attempt",
        ),
        UniqueConstraint(
            "student_id",
            "accepted_day_lock",
            name="uq_submissions_one_accepted_per_day",
        ),
        UniqueConstraint(
            "leetcode_submission_id",
            name="uq_submissions_leetcode_submission_id",
        ),
        UniqueConstraint(
            "idempotency_key",
            name="uq_submissions_idempotency_key",
        ),
        Index("ix_submissions_status_day", "status", "competition_day"),
        Index("ix_submissions_status_submitted_at", "status", "submitted_at"),
        Index("ix_submissions_student_day", "student_id", "competition_day"),
        Index("ix_submissions_student_day_latest", "student_id", "competition_day", "is_latest"),
        Index("ix_submissions_student_submitted_at", "student_id", "submitted_at"),
        Index("ix_submissions_challenge_status", "challenge_id", "status"),
        Index("ix_submissions_submitted_at", "submitted_at"),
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
    submission_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, default="leetcode_url", server_default="leetcode_url"
    )
    coding_session_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("coding_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    programming_language: Mapped[str | None] = mapped_column(String(24), nullable=True)
    source_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    leetcode_username: Mapped[str] = mapped_column(String(80), nullable=False)
    submission_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    leetcode_submission_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    active_solving_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    exit_modal_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_time_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    elapsed_seconds_at_submit: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    exit_count_at_submit: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    is_latest: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    superseded_by_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("submissions.id", ondelete="SET NULL"),
        nullable=True,
    )
    accepted_day_lock: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    submitted_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False)
    within_window: Mapped[bool] = mapped_column(Boolean, nullable=False)
    window_override_approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    reviewed_by_admin_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="SET NULL"),
        nullable=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    awarded_difficulty_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    awarded_time_bonus: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    scoring_config_version: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("scoring_configs.version", ondelete="SET NULL"),
        nullable=True,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    student = relationship("Student", back_populates="submissions")
    challenge = relationship("Challenge", back_populates="submissions")
    coding_session = relationship("CodingSession", back_populates="submissions")
    reviewed_by_admin = relationship("Admin", back_populates="submissions_reviewed")
    scoring_config = relationship(
        "ScoringConfig",
        back_populates="submissions",
        foreign_keys=[scoring_config_version],
    )
    point_transactions = relationship(
        "PointTransaction",
        back_populates="related_submission",
        passive_deletes="all",
    )

    @validates("status")
    def _sync_accepted_lock_on_status(self, _key: str, value: str) -> str:
        if value == "accepted" and self.competition_day is not None:
            self.accepted_day_lock = self.competition_day
        else:
            self.accepted_day_lock = None
        return value


@event.listens_for(Submission, "before_insert")
@event.listens_for(Submission, "before_update")
def _sync_submission_accepted_day_lock(_mapper, _connection, target: Submission) -> None:
    target.accepted_day_lock = (
        target.competition_day if target.status == "accepted" else None
    )
