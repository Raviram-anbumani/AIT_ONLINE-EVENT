from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.time_ist import (
    CompetitionContext,
    ensure_utc,
)
from app.db.validators import DEFAULT_CODING_TIME_BONUS_TIERS
from app.models.coding_session import CodingSession
from app.models.competition import CompetitionSettings
from app.models.daily_login import DailyLogin
from app.models.scoring_config import ScoringConfig
from app.models.submission import Submission
from app.services.achievement_service import evaluate_achievements_for_student
from app.services.points_service import (
    create_point_transaction_idempotent,
    load_active_scoring_config,
)
from app.services.streak_service import (
    compute_accepted_streak_metrics,
    evaluate_and_award_streak_milestones,
)


def resolve_difficulty_points(difficulty: str, cfg: ScoringConfig) -> int:
    mapping = {
        "Easy": int(cfg.easy_points),
        "Medium": int(cfg.medium_points),
        "Hard": int(cfg.hard_points),
    }
    return mapping.get(difficulty, 0)


def get_student_challenge_active_seconds(
    db: Session,
    *,
    student_id: str,
    challenge_id: str,
) -> int:
    """
    Authoritative active solving duration in seconds accumulated across all permitted
    coding sessions for this student and challenge.
    """
    durations = list(
        db.scalars(
            select(CodingSession.active_duration_seconds).where(
                CodingSession.student_id == student_id,
                CodingSession.challenge_id == challenge_id,
            )
        ).all()
    )
    return sum(max(0, int(val or 0)) for val in durations)


def calculate_coding_active_time_bonus(
    active_seconds: int,
    *,
    scoring_config: ScoringConfig,
    within_window: bool = True,
) -> int:
    """
    Calculate bonus points strictly from accumulated active coding time (in seconds)
    against the disjoint configured tiers. Old hourly submission bonuses are removed.
    """
    if not within_window or not getattr(scoring_config, "coding_time_bonus_enabled", True):
        return 0

    safe_sec = max(0, int(active_seconds or 0))
    tiers = (
        scoring_config.coding_time_bonus_tiers_json
        or DEFAULT_CODING_TIME_BONUS_TIERS
    )
    for tier in tiers:
        min_s = int(tier.get("min_seconds", 0))
        max_s = tier.get("max_seconds")
        if max_s is None:
            if safe_sec >= min_s:
                return max(0, int(tier.get("bonus", 0)))
        else:
            if min_s <= safe_sec <= int(max_s):
                return max(0, int(tier.get("bonus", 0)))
    return 0


def calculate_time_bonus_from_config(
    submitted_at_utc: datetime,
    challenge_date: date | None,
    *,
    comp_settings: CompetitionSettings,
    scoring_config: ScoringConfig,
    within_window: bool = True,
    active_coding_seconds: int | None = None,
) -> int:
    """
    Evaluate coding active-time bonus for a submission.
    Old hour-of-day bonus intervals are discontinued and no longer calculated.
    """
    _ = (submitted_at_utc, challenge_date, comp_settings)
    if active_coding_seconds is None:
        return 0
    return calculate_coding_active_time_bonus(
        active_coding_seconds,
        scoring_config=scoring_config,
        within_window=within_window,
    )


def score_accepted_submission(
    db: Session,
    *,
    submission: Submission,
    comp_settings: CompetitionSettings,
    ctx: CompetitionContext,
    awarded_at_utc: datetime,
    violation_deduction: int = 0,
) -> dict[str, int]:
    """
    Atomically award difficulty points, coding active-time bonus, streak milestones,
    optional completion bonus (when enabled), and achievements upon first acceptance.
    Preserves historical records; prevents duplicate point grants via idempotency keys.
    """
    cfg = load_active_scoring_config(db)
    awarded_ts = ensure_utc(awarded_at_utc)
    challenge = submission.challenge

    diff_points = resolve_difficulty_points(challenge.difficulty, cfg)

    active_seconds = get_student_challenge_active_seconds(
        db,
        student_id=submission.student_id,
        challenge_id=submission.challenge_id,
    )
    if active_seconds == 0 and submission.active_solving_seconds:
        active_seconds = max(0, int(submission.active_solving_seconds or 0))

    has_arena_time = (
        submission.submission_mode == "coding_arena" or active_seconds > 0
    )
    time_bonus_points = (
        calculate_coding_active_time_bonus(
            active_seconds,
            scoring_config=cfg,
            within_window=submission.within_window,
        )
        if has_arena_time
        else 0
    )

    deduction_points = max(0, int(violation_deduction or 0))

    if diff_points > 0:
        create_point_transaction_idempotent(
            db,
            student_id=submission.student_id,
            transaction_type="challenge_difficulty",
            points=diff_points,
            description=f"Day {submission.competition_day} accepted ({challenge.difficulty})",
            idempotency_key=f"submission:{submission.id}:difficulty",
            scoring_config_version=cfg.version,
            related_submission_id=submission.id,
            competition_day=submission.competition_day,
            created_at=awarded_ts,
        )

    if time_bonus_points > 0:
        mins = active_seconds // 60
        secs = active_seconds % 60
        create_point_transaction_idempotent(
            db,
            student_id=submission.student_id,
            transaction_type="time_bonus",
            points=time_bonus_points,
            description=(
                f"Day {submission.competition_day} coding active-time bonus ({mins}m {secs:02d}s)"
            ),
            idempotency_key=f"submission:{submission.id}:time_bonus",
            scoring_config_version=cfg.version,
            related_submission_id=submission.id,
            competition_day=submission.competition_day,
            created_at=awarded_ts,
        )

    if deduction_points > 0:
        create_point_transaction_idempotent(
            db,
            student_id=submission.student_id,
            transaction_type="manual_adjustment",
            points=-deduction_points,
            description=f"Day {submission.competition_day} proctoring deduction",
            idempotency_key=f"submission:{submission.id}:deduction",
            scoring_config_version=cfg.version,
            related_submission_id=submission.id,
            competition_day=submission.competition_day,
            created_at=awarded_ts,
        )

    accepted_rows = list(
        db.scalars(
            select(Submission)
            .options(joinedload(Submission.challenge))
            .where(
                Submission.student_id == submission.student_id,
                Submission.status == "accepted",
            )
        ).all()
    )
    accepted_days = {row.competition_day for row in accepted_rows}
    hard_solved = sum(
        1 for row in accepted_rows if row.challenge and row.challenge.difficulty == "Hard"
    )
    solved_count = len(accepted_days)

    streak_metrics = compute_accepted_streak_metrics(
        accepted_days,
        current_day=ctx.current_day,
        total_days=ctx.total_days,
        competition_status=ctx.status,
        is_window_open=ctx.is_submission_window_open,
    )

    new_milestones = evaluate_and_award_streak_milestones(
        db,
        student_id=submission.student_id,
        comp_settings=comp_settings,
        scoring_config=cfg,
        longest_streak=streak_metrics.longest_streak,
        awarded_at_utc=awarded_ts,
    )

    completion_bonus_points = 0
    if (
        cfg.completion_bonus_enabled
        and cfg.completion_bonus > 0
        and solved_count >= ctx.total_days
    ):
        _, bonus_created = create_point_transaction_idempotent(
            db,
            student_id=submission.student_id,
            transaction_type="completion_bonus",
            points=int(cfg.completion_bonus),
            description=f"Completed all {ctx.total_days} Decade Dash challenges",
            idempotency_key=f"student:{submission.student_id}:completion_bonus:{comp_settings.id}",
            scoring_config_version=cfg.version,
            created_at=awarded_ts,
        )
        if bonus_created:
            completion_bonus_points = int(cfg.completion_bonus)

    evaluate_achievements_for_student(
        db,
        student_id=submission.student_id,
        solved_count=solved_count,
        longest_streak=streak_metrics.longest_streak,
        hard_solved=hard_solved,
        unlocked_at_utc=awarded_ts,
    )

    return {
        "scoring_config_version": cfg.version,
        "difficulty_points": diff_points,
        "time_bonus_points": time_bonus_points,
        "deduction_points": deduction_points,
        "streak_milestones_awarded": len(new_milestones),
        "completion_bonus_points": completion_bonus_points,
    }


def score_daily_login(
    db: Session,
    *,
    daily_login: DailyLogin,
    comp_settings: CompetitionSettings,
) -> tuple[int, int]:
    """
    Award configured daily login points once inside the active login transaction.
    Returns (awarded_points, scoring_config_version).
    """
    _ = comp_settings
    cfg = load_active_scoring_config(db)
    login_pts = max(0, int(cfg.login_points))

    daily_login.awarded_points = login_pts
    daily_login.scoring_config_version = cfg.version
    db.flush()

    if login_pts > 0:
        create_point_transaction_idempotent(
            db,
            student_id=daily_login.student_id,
            transaction_type="daily_login",
            points=login_pts,
            description=f"Daily login participation reward for Day {daily_login.competition_day}",
            idempotency_key=f"daily_login:{daily_login.id}:login",
            scoring_config_version=cfg.version,
            related_event_id=daily_login.id,
            competition_day=daily_login.competition_day,
            created_at=ensure_utc(daily_login.logged_in_at),
        )

    return login_pts, cfg.version
