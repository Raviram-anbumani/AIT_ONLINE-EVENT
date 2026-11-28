import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class AchievementDefinition(Base):
    __tablename__ = "achievement_definitions"
    __table_args__ = (
        CheckConstraint(
            "metric IN ('solvedCount', 'longestStreak', 'hardSolved')",
            name="ck_achievement_definitions_metric",
        ),
        CheckConstraint("target >= 1", name="ck_achievement_definitions_target_pos"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    requirement: Mapped[str] = mapped_column(String(120), nullable=False)
    icon_name: Mapped[str] = mapped_column(String(40), nullable=False)
    accent: Mapped[str] = mapped_column(String(32), nullable=False)
    points_hint: Mapped[str] = mapped_column(String(80), nullable=False)
    metric: Mapped[str] = mapped_column(String(40), nullable=False)
    target: Mapped[int] = mapped_column(Integer, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    student_achievements = relationship(
        "StudentAchievement", back_populates="definition", passive_deletes="all"
    )


class StudentAchievement(Base):
    __tablename__ = "student_achievements"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "badge_id", name="uq_student_achievements_student_badge"
        ),
        Index("ix_student_achievements_student_seen", "student_id", "seen"),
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
    badge_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("achievement_definitions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    unlocked_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False)
    seen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    student = relationship("Student", back_populates="achievements")
    definition = relationship("AchievementDefinition", back_populates="student_achievements")
