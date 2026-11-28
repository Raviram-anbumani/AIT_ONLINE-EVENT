import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint(
            "account_type IN ('student', 'admin')",
            name="ck_auth_sessions_account_type",
        ),
        CheckConstraint(
            "(account_type = 'student' AND student_id IS NOT NULL AND admin_id IS NULL) "
            "OR (account_type = 'admin' AND admin_id IS NOT NULL AND student_id IS NULL)",
            name="ck_auth_sessions_account_owner",
        ),
        UniqueConstraint(
            "refresh_token_hash", name="uq_auth_sessions_refresh_token_hash"
        ),
        Index("ix_auth_sessions_family_id", "family_id"),
        Index("ix_auth_sessions_student_active", "student_id", "revoked_at"),
        Index("ix_auth_sessions_admin_active", "admin_id", "revoked_at"),
        Index("ix_auth_sessions_expires_at", "expires_at"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    family_id: Mapped[str] = mapped_column(String(36), nullable=False)
    parent_session_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("auth_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    account_type: Mapped[str] = mapped_column(String(16), nullable=False)
    student_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=True,
    )
    admin_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="CASCADE"),
        nullable=True,
    )
    refresh_token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    remember_me: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    device_label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False)
    last_used_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    rotated_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    revoked_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    student = relationship("Student", back_populates="auth_sessions")
    admin = relationship("Admin", back_populates="auth_sessions")
