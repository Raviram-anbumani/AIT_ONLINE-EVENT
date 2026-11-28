import uuid

from sqlalchemy import Boolean, CheckConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class Admin(Base):
    __tablename__ = "admins"
    __table_args__ = (
        CheckConstraint("role IN ('super_admin', 'admin')", name="ck_admins_role"),
        UniqueConstraint("email", name="uq_admins_email"),
        Index("ix_admins_role_active", "role", "is_active"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="admin")
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False)
    avatar_color: Mapped[str] = mapped_column(String(16), nullable=False, default="#5741C8")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )
    last_login_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)

    challenges_created = relationship(
        "Challenge",
        back_populates="created_by_admin",
        foreign_keys="Challenge.created_by_admin_id",
    )
    challenges_modified = relationship(
        "Challenge",
        back_populates="updated_by_admin",
        foreign_keys="Challenge.updated_by_admin_id",
    )
    submissions_reviewed = relationship(
        "Submission", back_populates="reviewed_by_admin"
    )
    point_adjustments = relationship(
        "PointAdjustment", back_populates="admin"
    )
    point_transactions = relationship(
        "PointTransaction", back_populates="related_admin"
    )
    announcements = relationship(
        "Announcement",
        back_populates="created_by_admin",
        foreign_keys="Announcement.created_by_admin_id",
    )
    announcements_updated = relationship(
        "Announcement",
        back_populates="updated_by_admin",
        foreign_keys="Announcement.updated_by_admin_id",
    )
    audit_logs = relationship(
        "AuditLog", back_populates="admin"
    )
    scoring_configs_created = relationship(
        "ScoringConfig",
        back_populates="created_by_admin",
        foreign_keys="ScoringConfig.created_by_admin_id",
    )
    scoring_configs_updated = relationship(
        "ScoringConfig",
        back_populates="updated_by_admin",
        foreign_keys="ScoringConfig.updated_by_admin_id",
    )
    scoring_configs_activated = relationship(
        "ScoringConfig",
        back_populates="activated_by_admin",
        foreign_keys="ScoringConfig.activated_by_admin_id",
    )
    frozen_competitions = relationship(
        "CompetitionSettings", back_populates="frozen_by_admin"
    )
    auth_sessions = relationship(
        "AuthSession", back_populates="admin", passive_deletes="all"
    )
