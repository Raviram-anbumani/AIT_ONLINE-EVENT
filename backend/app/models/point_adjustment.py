import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class PointAdjustment(Base):
    __tablename__ = "point_adjustments"
    __table_args__ = (
        CheckConstraint("amount != 0", name="ck_point_adjustments_non_zero"),
        UniqueConstraint(
            "point_transaction_id", name="uq_point_adjustments_point_transaction_id"
        ),
        Index("ix_point_adjustments_student_created", "student_id", "created_at"),
        Index("ix_point_adjustments_admin_id", "admin_id"),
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
    admin_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="RESTRICT"),
        nullable=False,
    )
    point_transaction_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("point_transactions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_points: Mapped[int] = mapped_column(Integer, nullable=False)
    new_points: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    student = relationship("Student", back_populates="point_adjustments")
    admin = relationship("Admin", back_populates="point_adjustments")
    point_transaction = relationship("PointTransaction", back_populates="point_adjustment")
