from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.time_ist import ensure_utc
from app.models.achievement import AchievementDefinition, StudentAchievement


def evaluate_achievements_for_student(
    db: Session,
    *,
    student_id: str,
    solved_count: int,
    longest_streak: int,
    hard_solved: int,
    unlocked_at_utc: datetime,
) -> list[StudentAchievement]:
    """
    Idempotently unlock eligible badge definitions for a student based strictly
    on verified server metrics (solvedCount, longestStreak, hardSolved).
    """
    definitions = list(
        db.scalars(
            select(AchievementDefinition).order_by(
                AchievementDefinition.display_order.asc()
            )
        ).all()
    )
    if not definitions:
        return []

    existing_badge_ids = set(
        db.scalars(
            select(StudentAchievement.badge_id).where(
                StudentAchievement.student_id == student_id
            )
        ).all()
    )

    metrics = {
        "solvedCount": solved_count,
        "longestStreak": longest_streak,
        "hardSolved": hard_solved,
    }
    unlocked_ts = ensure_utc(unlocked_at_utc)
    newly_unlocked: list[StudentAchievement] = []

    for badge in definitions:
        if badge.id in existing_badge_ids:
            continue
        metric_val = metrics.get(badge.metric, 0)
        if metric_val < badge.target:
            continue

        row = StudentAchievement(
            student_id=student_id,
            badge_id=badge.id,
            unlocked_at=unlocked_ts,
            seen=False,
            is_demo=False,
        )
        created = True
        try:
            with db.begin_nested():
                db.add(row)
                db.flush()
        except IntegrityError:
            created = False

        if created:
            newly_unlocked.append(row)
            existing_badge_ids.add(badge.id)

    return newly_unlocked


def get_student_achievements_summary(
    db: Session,
    *,
    student_id: str,
) -> list[dict]:
    """Return earned student achievements joined with canonical definitions."""
    rows = db.execute(
        select(StudentAchievement, AchievementDefinition)
        .join(
            AchievementDefinition,
            StudentAchievement.badge_id == AchievementDefinition.id,
        )
        .where(StudentAchievement.student_id == student_id)
        .order_by(AchievementDefinition.display_order.asc())
    ).all()

    return [
        {
            "badge_id": definition.id,
            "name": definition.name,
            "description": definition.description,
            "requirement": definition.requirement,
            "icon_name": definition.icon_name,
            "accent": definition.accent,
            "points_hint": definition.points_hint,
            "unlocked_at": ensure_utc(award.unlocked_at),
            "seen": award.seen,
        }
        for award, definition in rows
    ]
