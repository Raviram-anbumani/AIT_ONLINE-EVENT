from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.time_ist import ensure_utc
from app.models.competition import CompetitionSettings
from app.models.scoring_config import ScoringConfig
from app.models.streak_milestone import StreakMilestoneAward
from app.services.points_service import create_point_transaction_idempotent


@dataclass(frozen=True, slots=True)
class StreakMetrics:
    current_streak: int
    longest_streak: int
    runs: tuple[tuple[int, int, int], ...]  # (start_day, end_day, length)


def compute_accepted_streak_metrics(
    accepted_days: set[int],
    *,
    current_day: int,
    total_days: int = 30,
    competition_status: str = "active",
    is_window_open: bool = True,
) -> StreakMetrics:
    """
    Compute streaks strictly from persisted accepted competition days (1..total_days).
    - Pending, rejected, or missed days never extend a streak and break runs cleanly.
    - Handles out-of-order acceptance verification by evaluating contiguous integer runs.
    """
    runs_list: list[tuple[int, int, int]] = []
    run_start: int | None = None
    run_len = 0

    for day in range(1, total_days + 1):
        if day in accepted_days:
            if run_start is None:
                run_start = day
            run_len += 1
        elif run_len > 0 and run_start is not None:
            runs_list.append((run_start, day - 1, run_len))
            run_start = None
            run_len = 0

    if run_len > 0 and run_start is not None:
        runs_list.append((run_start, total_days, run_len))

    longest_streak = max((length for _, _, length in runs_list), default=0)

    if competition_status == "upcoming" or current_day <= 0:
        current_streak = 0
    elif competition_status == "completed":
        current_streak = 0
        for day in range(total_days, 0, -1):
            if day in accepted_days:
                current_streak += 1
            else:
                break
    else:
        bounded_today = min(current_day, total_days)
        if bounded_today in accepted_days:
            anchor = bounded_today
        elif is_window_open:
            anchor = bounded_today - 1
        else:
            anchor = 0

        current_streak = 0
        for day in range(anchor, 0, -1):
            if day in accepted_days:
                current_streak += 1
            else:
                break

    return StreakMetrics(
        current_streak=current_streak,
        longest_streak=longest_streak,
        runs=tuple(runs_list),
    )


def evaluate_and_award_streak_milestones(
    db: Session,
    *,
    student_id: str,
    comp_settings: CompetitionSettings,
    scoring_config: ScoringConfig,
    longest_streak: int,
    awarded_at_utc: datetime,
) -> list[StreakMilestoneAward]:
    """
    Idempotently award newly reached streak milestones (e.g. 3, 7, 15, 30 days)
    along with matching immutable ledger transactions.
    """
    newly_awarded: list[StreakMilestoneAward] = []
    awarded_ts = ensure_utc(awarded_at_utc)

    for milestone in scoring_config.streak_milestones_json:
        milestone_days = int(milestone["days"])
        bonus = int(milestone["bonus"])
        if longest_streak < milestone_days:
            continue

        existing_award = db.scalar(
            select(StreakMilestoneAward).where(
                StreakMilestoneAward.student_id == student_id,
                StreakMilestoneAward.milestone_days == milestone_days,
            )
        )
        if existing_award is not None:
            continue

        award = StreakMilestoneAward(
            student_id=student_id,
            milestone_days=milestone_days,
            awarded_points=bonus,
            scoring_config_version=scoring_config.version,
            awarded_at=awarded_ts,
            is_demo=False,
        )
        created = True
        try:
            with db.begin_nested():
                db.add(award)
                db.flush()
        except IntegrityError:
            created = False

        if not created:
            continue

        if bonus > 0:
            create_point_transaction_idempotent(
                db,
                student_id=student_id,
                transaction_type="streak_bonus",
                points=bonus,
                description=f"{milestone_days}-day solving streak milestone bonus",
                idempotency_key=f"student:{student_id}:milestone:{milestone_days}:{comp_settings.id}",
                scoring_config_version=scoring_config.version,
                related_event_id=award.id,
                created_at=awarded_ts,
            )
        newly_awarded.append(award)

    return newly_awarded


def get_next_streak_milestone_info(
    *,
    current_streak: int,
    unlocked_milestone_days: set[int],
    milestones: list[dict],
) -> tuple[int | None, int | None, int | None]:
    """Return (next_days, next_bonus, days_remaining) for the next unearned milestone."""
    for entry in sorted(milestones, key=lambda m: int(m["days"])):
        days = int(entry["days"])
        bonus = int(entry["bonus"])
        if days not in unlocked_milestone_days:
            remaining = max(0, days - current_streak)
            return days, bonus, remaining
    return None, None, None
