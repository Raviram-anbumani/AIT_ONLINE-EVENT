import uuid

from sqlalchemy import Boolean, CheckConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint(
            "account_status IN ('active', 'suspended')",
            name="ck_students_account_status",
        ),
        UniqueConstraint("reg_no", name="uq_students_reg_no"),
        UniqueConstraint("email", name="uq_students_email"),
        Index("ix_students_leetcode_username", "leetcode_username"),
        Index("ix_students_account_status", "account_status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    reg_no: Mapped[str] = mapped_column(String(32), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    college: Mapped[str] = mapped_column(String(120), nullable=False, default="SVCE")
    department: Mapped[str] = mapped_column(String(120), nullable=False)
    year: Mapped[str] = mapped_column(String(40), nullable=False)
    leetcode_username: Mapped[str] = mapped_column(String(80), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    avatar_color: Mapped[str] = mapped_column(String(16), nullable=False, default="#7357E8")
    account_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default="active"
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )
    last_login_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)

    submissions = relationship(
        "Submission", back_populates="student", passive_deletes="all"
    )
    daily_logins = relationship(
        "DailyLogin", back_populates="student", passive_deletes="all"
    )
    streak_milestone_awards = relationship(
        "StreakMilestoneAward", back_populates="student", passive_deletes="all"
    )
    point_transactions = relationship(
        "PointTransaction", back_populates="student", passive_deletes="all"
    )
    point_adjustments = relationship(
        "PointAdjustment", back_populates="student", passive_deletes="all"
    )
    achievements = relationship(
        "StudentAchievement", back_populates="student", passive_deletes="all"
    )
    notifications = relationship(
        "Notification", back_populates="student", passive_deletes="all"
    )
    activities = relationship(
        "StudentActivity", back_populates="student", passive_deletes="all"
    )
    leaderboard_snapshots = relationship(
        "LeaderboardSnapshot", back_populates="student", passive_deletes="all"
    )
    auth_sessions = relationship(
        "AuthSession", back_populates="student", passive_deletes="all"
    )
