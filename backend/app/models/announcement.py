import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class Announcement(Base):
    __tablename__ = "announcements"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'published', 'archived')",
            name="ck_announcements_status",
        ),
        Index("ix_announcements_status_published", "status", "published_at"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False, default="General")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    scheduled_for: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    published_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
    archived_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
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
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    created_by_admin = relationship(
        "Admin",
        back_populates="announcements",
        foreign_keys=[created_by_admin_id],
    )
    updated_by_admin = relationship(
        "Admin",
        back_populates="announcements_updated",
        foreign_keys=[updated_by_admin_id],
    )
    notifications = relationship("Notification", back_populates="announcement")
