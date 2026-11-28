from dataclasses import dataclass
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.time_ist import ensure_utc, get_authoritative_now_utc
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig


@dataclass(frozen=True, slots=True)
class PointBreakdown:
    """Student point summary strictly derived from immutable point_transactions."""

    total_points: int
    difficulty_points: int
    time_bonus_points: int
    daily_login_points: int
    streak_bonus_points: int
    completion_bonus_points: int
    adjustment_points: int


def load_active_scoring_config(db: Session) -> ScoringConfig:
    """Fetch the single active versioned ScoringConfig row."""
    cfg = db.scalar(
        select(ScoringConfig)
        .where(ScoringConfig.is_active.is_(True))
        .limit(1)
    )
    if cfg is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Active scoring configuration has not been initialized.",
        )
    return cfg


def create_point_transaction_idempotent(
    db: Session,
    *,
    student_id: str,
    transaction_type: str,
    points: int,
    description: str,
    idempotency_key: str,
    scoring_config_version: int | None = None,
    related_submission_id: str | None = None,
    related_event_id: str | None = None,
    related_admin_id: str | None = None,
    competition_day: int | None = None,
    created_at: datetime | None = None,
) -> tuple[PointTransaction, bool]:
    """
    Append an immutable ledger entry guarded by DB unique idempotency_key.
    Returns (transaction, newly_created). Never updates or deletes prior rows.
    """
    existing = db.scalar(
        select(PointTransaction).where(
            PointTransaction.idempotency_key == idempotency_key
        )
    )
    if existing is not None:
        return existing, False

    tx = PointTransaction(
        student_id=student_id,
        related_submission_id=related_submission_id,
        related_event_id=related_event_id,
        competition_day=competition_day,
        transaction_type=transaction_type,
        points=points,
        description=description[:500],
        scoring_config_version=scoring_config_version,
        related_admin_id=related_admin_id,
        idempotency_key=idempotency_key,
        is_demo=False,
        created_at=ensure_utc(created_at or get_authoritative_now_utc()),
    )

    try:
        with db.begin_nested():
            db.add(tx)
            db.flush()
        return tx, True
    except IntegrityError:
        raced = db.scalar(
            select(PointTransaction).where(
                PointTransaction.idempotency_key == idempotency_key
            )
        )
        if raced is not None:
            return raced, False
        raise


def get_student_point_breakdown(db: Session, *, student_id: str) -> PointBreakdown:
    """Aggregate immutable ledger transactions into categorized point totals."""
    rows = db.execute(
        select(
            PointTransaction.transaction_type,
            func.coalesce(func.sum(PointTransaction.points), 0),
        )
        .where(PointTransaction.student_id == student_id)
        .group_by(PointTransaction.transaction_type)
    ).all()

    totals: dict[str, int] = {str(tx_type): int(pts or 0) for tx_type, pts in rows}
    difficulty_points = totals.get("challenge_difficulty", 0)
    time_bonus_points = totals.get("time_bonus", 0)
    daily_login_points = totals.get("daily_login", 0)
    streak_bonus_points = totals.get("streak_bonus", 0)
    completion_bonus_points = totals.get("completion_bonus", 0)
    adjustment_points = (
        totals.get("manual_adjustment", 0)
        + totals.get("correction", 0)
        + totals.get("reversal", 0)
    )
    total_points = (
        difficulty_points
        + time_bonus_points
        + daily_login_points
        + streak_bonus_points
        + completion_bonus_points
        + adjustment_points
    )

    return PointBreakdown(
        total_points=total_points,
        difficulty_points=difficulty_points,
        time_bonus_points=time_bonus_points,
        daily_login_points=daily_login_points,
        streak_bonus_points=streak_bonus_points,
        completion_bonus_points=completion_bonus_points,
        adjustment_points=adjustment_points,
    )
