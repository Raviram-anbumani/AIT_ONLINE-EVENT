import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    event,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow
from app.db.validators import (
    DEFAULT_CODING_TIME_BONUS_TIERS,
    validate_coding_time_bonus_tiers_config,
    validate_streak_milestones_config,
    validate_time_bonus_intervals_config,
)


class ScoringConfig(Base):
    __tablename__ = "scoring_configs"
    __table_args__ = (
        CheckConstraint("easy_points >= 0", name="ck_scoring_easy_non_neg"),
        CheckConstraint("medium_points >= 0", name="ck_scoring_medium_non_neg"),
        CheckConstraint("hard_points >= 0", name="ck_scoring_hard_non_neg"),
        CheckConstraint("login_points >= 0", name="ck_scoring_login_non_neg"),
        CheckConstraint("completion_bonus >= 0", name="ck_scoring_completion_non_neg"),
        CheckConstraint(
            "(is_active = 1 AND active_slot = 1) OR (is_active = 0 AND active_slot IS NULL)",
            name="ck_scoring_configs_active_slot_sync",
        ),
        UniqueConstraint("version", name="uq_scoring_configs_version"),
        UniqueConstraint("active_slot", name="uq_scoring_configs_single_active"),
        Index("ix_scoring_configs_is_active", "is_active"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    easy_points: Mapped[int] = mapped_column(Integer, nullable=False)
    medium_points: Mapped[int] = mapped_column(Integer, nullable=False)
    hard_points: Mapped[int] = mapped_column(Integer, nullable=False)
    login_points: Mapped[int] = mapped_column(Integer, nullable=False)
    completion_bonus: Mapped[int] = mapped_column(Integer, nullable=False)
    streak_milestones_json: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    time_bonus_intervals_json: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    coding_time_bonus_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    coding_time_bonus_tiers_json: Mapped[list[dict]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: [dict(t) for t in DEFAULT_CODING_TIME_BONUS_TIERS],
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    active_slot: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=None)
    completion_bonus_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[UTCDateTime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )
    activated_at: Mapped[UTCDateTime | None] = mapped_column(UTCDateTime, nullable=True)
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
    activated_by_admin_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_by_admin = relationship(
        "Admin",
        back_populates="scoring_configs_created",
        foreign_keys=[created_by_admin_id],
    )
    updated_by_admin = relationship(
        "Admin",
        back_populates="scoring_configs_updated",
        foreign_keys=[updated_by_admin_id],
    )
    activated_by_admin = relationship(
        "Admin",
        back_populates="scoring_configs_activated",
        foreign_keys=[activated_by_admin_id],
    )
    submissions = relationship(
        "Submission",
        back_populates="scoring_config",
        foreign_keys="Submission.scoring_config_version",
    )
    daily_logins = relationship(
        "DailyLogin",
        back_populates="scoring_config",
        foreign_keys="DailyLogin.scoring_config_version",
    )
    streak_milestone_awards = relationship(
        "StreakMilestoneAward",
        back_populates="scoring_config",
        foreign_keys="StreakMilestoneAward.scoring_config_version",
    )
    point_transactions = relationship(
        "PointTransaction",
        back_populates="scoring_config",
        foreign_keys="PointTransaction.scoring_config_version",
    )

    @validates("is_active")
    def _sync_active_slot(self, _key: str, value: bool) -> bool:
        self.active_slot = 1 if value else None
        return bool(value)

    @validates("streak_milestones_json")
    def _validate_milestones(self, _key: str, value: list[dict]) -> list[dict]:
        return validate_streak_milestones_config(value)

    @validates("time_bonus_intervals_json")
    def _validate_intervals(self, _key: str, value: list[dict]) -> list[dict]:
        return validate_time_bonus_intervals_config(value, require_full_day=False)

    @validates("coding_time_bonus_tiers_json")
    def _validate_coding_tiers(self, _key: str, value: list[dict]) -> list[dict]:
        return validate_coding_time_bonus_tiers_config(value)


@event.listens_for(ScoringConfig, "before_insert")
@event.listens_for(ScoringConfig, "before_update")
def _ensure_scoring_config_invariants(_mapper, _connection, target: ScoringConfig) -> None:
    target.active_slot = 1 if target.is_active else None
    if target.time_bonus_intervals_json is None:
        target.time_bonus_intervals_json = []
    if target.coding_time_bonus_tiers_json is None:
        target.coding_time_bonus_tiers_json = [dict(t) for t in DEFAULT_CODING_TIME_BONUS_TIERS]
    validate_streak_milestones_config(target.streak_milestones_json)
    validate_coding_time_bonus_tiers_config(target.coding_time_bonus_tiers_json)
