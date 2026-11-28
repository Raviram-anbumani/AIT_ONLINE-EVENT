import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class PointTransaction(Base):
    __tablename__ = "point_transactions"
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ("
            "'challenge_difficulty', "
            "'time_bonus', "
            "'daily_login', "
            "'streak_bonus', "
            "'completion_bonus', "
            "'manual_adjustment', "
            "'reversal', "
            "'correction'"
            ")",
            name="ck_point_transactions_type",
        ),
        CheckConstraint(
            "(competition_day IS NULL) OR (competition_day >= 1 AND competition_day <= 30)",
            name="ck_point_transactions_competition_day",
        ),
        UniqueConstraint("idempotency_key", name="uq_point_transactions_idempotency_key"),
        Index("ix_point_transactions_student_created", "student_id", "created_at"),
        Index("ix_point_transactions_type", "transaction_type"),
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
    related_submission_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("submissions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    related_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    competition_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    scoring_config_version: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("scoring_configs.version", ondelete="SET NULL"),
        nullable=True,
    )
    related_admin_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="SET NULL"),
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    student = relationship("Student", back_populates="point_transactions")
    related_submission = relationship("Submission", back_populates="point_transactions")
    related_admin = relationship("Admin", back_populates="point_transactions")
    scoring_config = relationship(
        "ScoringConfig",
        back_populates="point_transactions",
        foreign_keys=[scoring_config_version],
    )
    point_adjustment = relationship(
        "PointAdjustment",
        back_populates="point_transaction",
        uselist=False,
    )
