from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.time_ist import (
    CompetitionContext,
    ensure_utc,
    is_within_submission_window,
    to_competition_tz,
)
from app.db.validators import parse_hhmm_to_minutes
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


def calculate_time_bonus_from_config(
    submitted_at_utc: datetime,
    challenge_date: date,
    *,
    comp_settings: CompetitionSettings,
    scoring_config: ScoringConfig,
    within_window: bool = True,
) -> int:
    """
    Calculate time bonus strictly from the original server-recorded `submitted_at`
    converted to the competition timezone (Asia/Kolkata), never from verification time.
    """
    if not within_window:
        return 0

    tz_name = comp_settings.timezone or "Asia/Kolkata"
    if not is_within_submission_window(
        submitted_at_utc,
        challenge_date,
        window_start=comp_settings.submission_window_start,
        window_end=comp_settings.submission_window_end,
        tz_name=tz_name,
    ):
        return 0

    local_dt = to_competition_tz(submitted_at_utc, tz_name)
    minute_of_day = local_dt.hour * 60 + local_dt.minute

    for interval in scoring_config.time_bonus_intervals_json:
        start_min = parse_hhmm_to_minutes(str(interval["startTime"]))
        end_min = parse_hhmm_to_minutes(str(interval["endTime"]))
        if start_min <= minute_of_day <= end_min:
            return max(0, int(interval["bonus"]))
    return 0


def score_accepted_submission(
    db: Session,
    *,
    submission: Submission,
    comp_settings: CompetitionSettings,
    ctx: CompetitionContext,
    awarded_at_utc: datetime,
) -> dict[str, int]:
    """
    Atomically award difficulty points, IST time bonus, streak milestones, optional
    completion bonus (only when explicitly enabled in active config), and achievements.
    Must be invoked inside the active accept_submission transaction prior to commit.
    """
    cfg = load_active_scoring_config(db)
    awarded_ts = ensure_utc(awarded_at_utc)
    submitted_ts = ensure_utc(submission.submitted_at)
    challenge = submission.challenge

    diff_points = resolve_difficulty_points(challenge.difficulty, cfg)
    time_bonus_points = calculate_time_bonus_from_config(
        submitted_ts,
        challenge.challenge_date,
        comp_settings=comp_settings,
        scoring_config=cfg,
        within_window=submission.within_window,
    )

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
        create_point_transaction_idempotent(
            db,
            student_id=submission.student_id,
            transaction_type="time_bonus",
            points=time_bonus_points,
            description=f"Day {submission.competition_day} IST submission time bonus",
            idempotency_key=f"submission:{submission.id}:time_bonus",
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
