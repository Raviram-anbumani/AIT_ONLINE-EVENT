from datetime import datetime, timedelta
import math

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.arena_config import (
    CODING_ASSESSMENT_RULES,
    MAX_EXITS_PER_CHALLENGE,
    RULES_VERSION,
    build_default_starter_code_map,
    normalize_enabled_languages,
)
from app.core.config import get_settings
from app.core.dev_clock import get_dev_clock_status
from app.core.time_ist import (
    CompetitionContext,
    compute_competition_context,
    ensure_utc,
    to_competition_tz,
)
from app.models.announcement import Announcement
from app.models.challenge import Challenge
from app.models.achievement import AchievementDefinition
from app.models.coding_session import CodingSession
from app.models.competition import CompetitionSettings
from app.models.daily_login import DailyLogin
from app.models.scoring_config import ScoringConfig
from app.models.streak_milestone import StreakMilestoneAward
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.competition import (
    AchievementDefinitionItem,
    AdminChallengeItem,
    CalendarDayChallengeSummary,
    CalendarDayEntry,
    EarnedAchievementItem,
    PaginatedAdminChallengesData,
    PaginatedStudentChallengesData,
    StudentAnnouncementItem,
    StudentCalendarData,
    StudentChallengeDetailData,
    StudentChallengeListItem,
    StudentChallengePublic,
    StudentChallengeSubmissionBrief,
    StudentCompetitionInfoData,
    StudentDashboardData,
    StudentProfileUpdateRequest,
    SubmissionWindowInfo,
    TodayChallengeData,
)
from app.services.achievement_service import get_student_achievements_summary
from app.services.points_service import get_student_point_breakdown
from app.services.streak_service import (
    compute_accepted_streak_metrics,
    get_next_streak_milestone_info,
)

COMPETITION_RULES_SUMMARY = [
    "Students must complete daily coding challenges inside the official Decade Dash coding arena.",
    "Students must read and accept the assessment instructions and stay in fullscreen throughout each session.",
    "Daily assessment window runs from 12:00:00 AM to 11:59:59 PM IST (closing at next day 12:00:00 AM IST).",
    "Code submissions are preserved per version and manually evaluated by event administrators.",
    "An attempt is consumed only on explicit coding-arena exit without an Accepted verdict (maximum "
    f"{MAX_EXITS_PER_CHALLENGE} unsuccessful exits per daily challenge).",
]


def load_competition_settings_or_404(db: Session) -> CompetitionSettings:
    settings_row = db.scalar(select(CompetitionSettings).limit(1))
    if settings_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Competition configuration has not been initialized.",
        )
    return settings_row


def _challenge_to_public(
    challenge: Challenge,
    comp_settings: CompetitionSettings | None = None,
) -> StudentChallengePublic:
    enabled_langs = (
        normalize_enabled_languages(challenge.supported_languages_json)
        if challenge.supported_languages_json
        else normalize_enabled_languages(
            comp_settings.supported_languages_json if comp_settings else None
        )
    )
    starter_map = build_default_starter_code_map(challenge.starter_code_json)
    return StudentChallengePublic(
        id=challenge.id,
        day_number=int(challenge.day_number or 0),
        challenge_date=challenge.challenge_date,  # type: ignore[arg-type]
        title=challenge.title,
        difficulty=challenge.difficulty,
        topic=challenge.topic,
        estimated_time=challenge.estimated_time,
        description=challenge.summary,
        hint=challenge.hint,
        input_format=challenge.input_format or "",
        output_format=challenge.output_format or "",
        examples=list(challenge.examples_json or []),
        constraints_text=challenge.constraints_text or "",
        supported_languages=enabled_langs,
        starter_code={k: starter_map[k] for k in enabled_langs if k in starter_map},
    )


def _submission_to_brief(
    submission: Submission,
    *,
    tz_name: str,
) -> StudentChallengeSubmissionBrief:
    submitted_utc = ensure_utc(submission.submitted_at)
    reviewed_utc = ensure_utc(submission.reviewed_at) if submission.reviewed_at else None
    verdict = (
        "ACCEPTED"
        if submission.status == "accepted"
        else "REJECTED"
        if submission.status == "rejected"
        else "PENDING_REVIEW"
    )
    return StudentChallengeSubmissionBrief(
        id=submission.id,
        status=submission.status,  # type: ignore[arg-type]
        verification_status=verdict,  # type: ignore[arg-type]
        submission_mode=submission.submission_mode or "coding_arena",  # type: ignore[arg-type]
        programming_language=submission.programming_language,
        attempt_number=submission.attempt_number,
        active_solving_seconds=int(submission.active_solving_seconds or 0),
        exit_count_at_submit=int(submission.exit_count_at_submit or 0),
        submitted_at=submitted_utc,
        submitted_at_ist=to_competition_tz(submitted_utc, tz_name),
        reviewed_at=reviewed_utc,
        reviewed_at_ist=(
            to_competition_tz(reviewed_utc, tz_name) if reviewed_utc is not None else None
        ),
        rejection_reason=(
            submission.rejection_reason if submission.status == "rejected" else None
        ),
    )


def _group_canonical_submissions_by_day(
    submissions: list[Submission],
) -> tuple[dict[int, Submission], dict[int, int]]:
    """
    Pick each competition day's representative submission for calendar/status resolution:
    accepted > pending > latest rejected attempt; plus attempt counts per day.
    """
    grouped: dict[int, list[Submission]] = {}
    for sub in submissions:
        grouped.setdefault(sub.competition_day, []).append(sub)

    canonical: dict[int, Submission] = {}
    counts: dict[int, int] = {}
    for day, items in grouped.items():
        counts[day] = len(items)
        accepted = [s for s in items if s.status == "accepted"]
        if accepted:
            canonical[day] = max(accepted, key=lambda s: s.attempt_number)
            continue
        pending = [s for s in items if s.status == "pending"]
        if pending:
            canonical[day] = max(pending, key=lambda s: s.attempt_number)
            continue
        non_superseded = [s for s in items if s.status != "superseded"]
        canonical[day] = max(non_superseded or items, key=lambda s: s.attempt_number)
    return canonical, counts


def _resolve_visible_day_state(
    *,
    day_number: int,
    canonical_sub: Submission | None,
    ctx: CompetitionContext,
) -> tuple[str, str | None, bool]:
    """Return (CalendarDayState, submission_status, solving_credit_earned) for a visible day."""
    if canonical_sub is not None:
        if canonical_sub.status == "accepted":
            return "Accepted", "accepted", True
        if canonical_sub.status == "pending":
            return "Pending", "pending", False
        if canonical_sub.status == "rejected":
            if day_number == ctx.current_day and ctx.status == "active":
                return (
                    "Rejected" if ctx.is_submission_window_open else "Missed",
                    "rejected",
                    False,
                )
            return "Rejected", "rejected", False

    if day_number == ctx.current_day and ctx.status == "active" and ctx.is_submission_window_open:
        return "Available", None, False
    return "Missed", None, False


def _evaluate_today_submission_policy(
    *,
    ctx: CompetitionContext,
    canonical_sub: Submission | None,
) -> tuple[str, bool, str]:
    """Return (submission_status, can_submit, explanatory_message) for today's challenge."""
    if canonical_sub is not None:
        if canonical_sub.status == "accepted":
            return (
                "accepted",
                False,
                "Your solution for today's challenge has already been accepted.",
            )
        if canonical_sub.status == "pending":
            return (
                "pending",
                False,
                "Your submission is awaiting coding club verification.",
            )
        if canonical_sub.status == "rejected":
            if ctx.is_submission_window_open:
                return (
                    "rejected",
                    True,
                    "Your previous attempt was rejected. You may submit another attempt before 11:59:59 PM IST.",
                )
            return (
                "rejected",
                False,
                "Your previous attempt was rejected and today's submission window has closed.",
            )

    if ctx.is_submission_window_open:
        return (
            "not_submitted",
            True,
            "Submission window is open until 11:59:59 PM IST.",
        )
    return (
        "unavailable",
        False,
        "Submission window is currently closed for today.",
    )


def get_student_competition_info(
    db: Session,
    *,
    now_utc: datetime,
) -> StudentCompetitionInfoData:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)
    clock_info = get_dev_clock_status(get_settings())
    return StudentCompetitionInfoData(
        competition_name=ctx.competition_name,
        tagline=ctx.tagline,
        description=(
            f"{ctx.competition_name}: {ctx.total_days}-day college coding competition "
            f"running from {ctx.start_date.isoformat()} to {ctx.end_date.isoformat()}."
        ),
        start_date=ctx.start_date,
        end_date=ctx.end_date,
        conclusion_date=ctx.conclusion_date,
        winner_announcement_period=ctx.winner_announcement_period,
        total_days=ctx.total_days,
        timezone=ctx.timezone_name,
        status=ctx.status,  # type: ignore[arg-type]
        current_day=ctx.current_day,
        completed_days=ctx.completed_days,
        submission_window_start=ctx.submission_window_start.strftime("%H:%M:%S"),
        submission_window_end=ctx.submission_window_end.strftime("%H:%M:%S"),
        submission_deadline_policy=(
            "Daily submission window opens at 12:00:00 AM IST and closes at "
            "11:59:59 PM IST (next day 12:00:00 AM IST)."
        ),
        is_submission_window_open=ctx.is_submission_window_open,
        server_time_ist=ctx.now_local,
        is_time_simulated=bool(clock_info["active"]),
        supported_languages=normalize_enabled_languages(
            comp_settings.supported_languages_json
        ),
        rules_version=RULES_VERSION,
        max_arena_exits=MAX_EXITS_PER_CHALLENGE,
        competition_rules=list(CODING_ASSESSMENT_RULES),
    )


def get_student_dashboard_summary(
    db: Session,
    *,
    student: Student,
    now_utc: datetime,
) -> StudentDashboardData:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    student_subs = list(
        db.scalars(
            select(Submission).where(
                Submission.student_id == student.id,
                Submission.competition_day <= ctx.visible_max_day,
            )
        ).all()
    )
    accepted_days = {s.competition_day for s in student_subs if s.status == "accepted"}
    accepted_count = len(accepted_days)
    latest_subs = [s for s in student_subs if getattr(s, "is_latest", True) and s.status != "superseded"]
    pending_count = sum(1 for s in latest_subs if s.status == "pending")
    rejected_count = sum(1 for s in latest_subs if s.status == "rejected")

    breakdown = get_student_point_breakdown(db, student_id=student.id)
    streak_metrics = compute_accepted_streak_metrics(
        accepted_days,
        current_day=ctx.current_day,
        total_days=ctx.total_days,
        competition_status=ctx.status,
        is_window_open=ctx.is_submission_window_open,
    )
    earned_achievements = [
        EarnedAchievementItem(**badge)
        for badge in get_student_achievements_summary(db, student_id=student.id)
    ]
    achievement_definitions = [
        AchievementDefinitionItem(
            id=d.id,
            name=d.name,
            description=d.description,
            requirement=d.requirement,
            icon_name=d.icon_name,
            accent=d.accent,
            points_hint=d.points_hint,
            metric=d.metric,
            target=d.target,
            display_order=d.display_order,
        )
        for d in db.scalars(
            select(AchievementDefinition).order_by(AchievementDefinition.display_order.asc())
        ).all()
    ]

    unlocked_milestones = set(
        db.scalars(
            select(StreakMilestoneAward.milestone_days).where(
                StreakMilestoneAward.student_id == student.id
            )
        ).all()
    )
    active_scoring_cfg = db.scalar(
        select(ScoringConfig).where(ScoringConfig.is_active.is_(True)).limit(1)
    )
    milestones_list = (
        active_scoring_cfg.streak_milestones_json if active_scoring_cfg else []
    )
    next_ms_days, next_ms_bonus, days_to_next_ms = get_next_streak_milestone_info(
        current_streak=streak_metrics.current_streak,
        unlocked_milestone_days=unlocked_milestones,
        milestones=milestones_list,
    )

    from app.services.leaderboard_service import compute_ranked_leaderboard_entries

    ranked_entries = compute_ranked_leaderboard_entries(
        db,
        comp_settings=comp_settings,
        ctx=ctx,
        current_student_id=student.id,
        include_suspended=False,
    )
    current_rank = next(
        (entry.rank for entry in ranked_entries if entry.student_id == student.id),
        None,
    )
    total_participants = len(ranked_entries)

    today_challenge_id: str | None = None
    today_challenge_available = False
    today_submission_status = "unavailable"
    today_submission_eligible = False
    has_submitted_today = False
    today_daily_login_recorded = False
    today_daily_login_points: int | None = None
    today_exits_used = 0
    today_exits_remaining = MAX_EXITS_PER_CHALLENGE
    today_arena_status = "NOT_STARTED"
    today_active_coding_seconds = 0
    today_projected_time_bonus = 0

    if ctx.status == "active" and 1 <= ctx.current_day <= ctx.total_days:
        today_challenge = db.scalar(
            select(Challenge).where(
                Challenge.challenge_date == ctx.today_local,
                Challenge.schedule_status == "scheduled",
            )
        )
        today_login = db.scalar(
            select(DailyLogin).where(
                DailyLogin.student_id == student.id,
                DailyLogin.competition_day == ctx.current_day,
            )
        )
        today_daily_login_recorded = today_login is not None
        today_daily_login_points = (
            int(today_login.awarded_points) if today_login is not None else None
        )

        if today_challenge is not None:
            today_challenge_available = True
            today_challenge_id = today_challenge.id
            today_subs = [
                s for s in student_subs if s.competition_day == today_challenge.day_number
            ]
            canonical_by_day, _ = _group_canonical_submissions_by_day(today_subs)
            canonical_today = canonical_by_day.get(today_challenge.day_number)
            has_submitted_today = len(today_subs) > 0
            today_submission_status, today_submission_eligible, _ = (
                _evaluate_today_submission_policy(ctx=ctx, canonical_sub=canonical_today)
            )
            from app.services.arena_service import compute_student_challenge_arena_metrics
            from app.services.scoring_service import calculate_coding_active_time_bonus

            (
                today_exits_used,
                today_exits_remaining,
                today_arena_status,
                today_active_coding_seconds,
            ) = compute_student_challenge_arena_metrics(
                db,
                student_id=student.id,
                challenge_id=today_challenge.id,
                competition_day=today_challenge.day_number,
                ctx=ctx,
            )
            if active_scoring_cfg is not None:
                today_projected_time_bonus = calculate_coding_active_time_bonus(
                    today_active_coding_seconds,
                    scoring_config=active_scoring_cfg,
                    within_window=ctx.is_submission_window_open,
                )
            if today_exits_used >= MAX_EXITS_PER_CHALLENGE:
                today_submission_eligible = False

    return StudentDashboardData(
        student=student,  # type: ignore[arg-type]
        competition_name=ctx.competition_name,
        competition_status=ctx.status,  # type: ignore[arg-type]
        start_date=ctx.start_date,
        end_date=ctx.end_date,
        current_day=ctx.current_day,
        total_days=ctx.total_days,
        completed_days=ctx.completed_days,
        accepted_challenges_count=accepted_count,
        pending_submissions_count=pending_count,
        rejected_submissions_count=rejected_count,
        current_streak=streak_metrics.current_streak,
        longest_streak=streak_metrics.longest_streak,
        total_points=breakdown.total_points,
        difficulty_points=breakdown.difficulty_points,
        time_bonus_points=breakdown.time_bonus_points,
        daily_login_points=breakdown.daily_login_points,
        streak_bonus_points=breakdown.streak_bonus_points,
        completion_bonus_points=breakdown.completion_bonus_points,
        adjustment_points=breakdown.adjustment_points,
        earned_achievements=earned_achievements,
        achievement_definitions=achievement_definitions,
        next_streak_milestone_days=next_ms_days,
        next_streak_milestone_bonus=next_ms_bonus,
        days_to_next_streak_milestone=days_to_next_ms,
        current_rank=current_rank,
        total_participants=total_participants,
        today_challenge_available=today_challenge_available,
        today_challenge_id=today_challenge_id,
        today_submission_status=today_submission_status,  # type: ignore[arg-type]
        today_submission_eligible=today_submission_eligible,
        has_submitted_today=has_submitted_today,
        today_daily_login_recorded=today_daily_login_recorded,
        today_daily_login_points=today_daily_login_points,
        today_exits_used=today_exits_used,
        today_exits_remaining=today_exits_remaining,
        today_arena_status=today_arena_status,
        today_active_coding_seconds=today_active_coding_seconds,
        today_projected_time_bonus=today_projected_time_bonus,
    )


def get_student_calendar(
    db: Session,
    *,
    student: Student,
    now_utc: datetime,
) -> StudentCalendarData:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    visible_challenges_by_day: dict[int, Challenge] = {}
    canonical_subs_by_day: dict[int, Submission] = {}

    if ctx.visible_max_date is not None and ctx.visible_max_day >= 1:
        # DB-layer confidentiality filter: strictly excludes future & draft challenges.
        visible_challenges = list(
            db.scalars(
                select(Challenge).where(
                    Challenge.schedule_status == "scheduled",
                    Challenge.challenge_date >= comp_settings.start_date,
                    Challenge.challenge_date <= ctx.visible_max_date,
                )
            ).all()
        )
        visible_challenges_by_day = {ch.day_number: ch for ch in visible_challenges}

        subs = list(
            db.scalars(
                select(Submission).where(
                    Submission.student_id == student.id,
                    Submission.competition_day <= ctx.visible_max_day,
                )
            ).all()
        )
        canonical_subs_by_day, _ = _group_canonical_submissions_by_day(subs)

    days: list[CalendarDayEntry] = []
    for day_number in range(1, ctx.total_days + 1):
        day_date = comp_settings.start_date + timedelta(days=day_number - 1)
        if ctx.status == "upcoming" or day_number > ctx.visible_max_day:
            # Strict generic placeholder: zero challenge IDs, titles, URLs, or difficulties.
            days.append(
                CalendarDayEntry(
                    day_number=day_number,
                    date=day_date,
                    state="Upcoming",
                    is_locked=True,
                    submission_status=None,
                    solving_credit_earned=False,
                    challenge=None,
                )
            )
            continue

        challenge = visible_challenges_by_day.get(day_number)
        canonical_sub = canonical_subs_by_day.get(day_number)
        if challenge is None and canonical_sub is None:
            day_state = "Missing"
            sub_status = None
            solving_credit = False
        else:
            day_state, sub_status, solving_credit = _resolve_visible_day_state(
                day_number=day_number,
                canonical_sub=canonical_sub,
                ctx=ctx,
            )
        days.append(
            CalendarDayEntry(
                day_number=day_number,
                date=day_date,
                state=day_state,  # type: ignore[arg-type]
                is_locked=False,
                submission_status=sub_status,  # type: ignore[arg-type]
                solving_credit_earned=solving_credit,
                challenge=(
                    CalendarDayChallengeSummary(
                        id=challenge.id,
                        title=challenge.title,
                        difficulty=challenge.difficulty,
                        topic=challenge.topic,
                    )
                    if challenge is not None
                    else None
                ),
            )
        )

    return StudentCalendarData(
        competition_name=ctx.competition_name,
        competition_status=ctx.status,  # type: ignore[arg-type]
        current_day=ctx.current_day,
        total_days=ctx.total_days,
        days=days,
    )


def get_student_today_challenge(
    db: Session,
    *,
    student: Student,
    now_utc: datetime,
) -> TodayChallengeData:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    if ctx.status == "upcoming":
        return TodayChallengeData(
            available=False,
            reason_code="competition_upcoming",
            competition_status=ctx.status,  # type: ignore[arg-type]
            current_day=ctx.current_day,
            challenge=None,
            window=None,
            submission_status="unavailable",
            latest_submission=None,
            attempts_count=0,
            can_submit=False,
            submission_message=(
                f"{ctx.competition_name} has not started yet. Day 1 opens on "
                f"{ctx.start_date.isoformat()} at 12:00:00 AM IST."
            ),
        )

    if ctx.status == "completed":
        return TodayChallengeData(
            available=False,
            reason_code="competition_completed",
            competition_status=ctx.status,  # type: ignore[arg-type]
            current_day=ctx.current_day,
            challenge=None,
            window=None,
            submission_status="unavailable",
            latest_submission=None,
            attempts_count=0,
            can_submit=False,
            submission_message=(
                f"The {ctx.total_days}-day {ctx.competition_name} challenge schedule has ended."
            ),
        )

    challenge = db.scalar(
        select(Challenge).where(
            Challenge.challenge_date == ctx.today_local,
            Challenge.schedule_status == "scheduled",
            Challenge.challenge_date >= comp_settings.start_date,
            Challenge.challenge_date <= comp_settings.end_date,
        )
    )
    window_info = SubmissionWindowInfo(
        opens_at_ist=ctx.window_opens_at_local,  # type: ignore[arg-type]
        closes_at_ist=ctx.window_display_close_local,  # type: ignore[arg-type]
        closes_at_exclusive_ist=ctx.window_closes_at_exclusive_local,  # type: ignore[arg-type]
        remaining_seconds=ctx.remaining_seconds,
        is_open=ctx.is_submission_window_open,
        policy="12:00:00 AM to 11:59:59 PM IST (next day 12:00:00 AM IST cutoff).",
    )

    if challenge is None:
        return TodayChallengeData(
            available=False,
            reason_code="challenge_not_scheduled",
            competition_status=ctx.status,  # type: ignore[arg-type]
            current_day=ctx.current_day,
            challenge=None,
            window=window_info,
            submission_status="unavailable",
            latest_submission=None,
            attempts_count=0,
            can_submit=False,
            submission_message="Today's challenge is not scheduled yet.",
        )

    today_subs = list(
        db.scalars(
            select(Submission)
            .where(
                Submission.student_id == student.id,
                Submission.competition_day == challenge.day_number,
            )
            .order_by(Submission.attempt_number.desc())
        ).all()
    )
    canonical_by_day, counts = _group_canonical_submissions_by_day(today_subs)
    canonical_today = canonical_by_day.get(challenge.day_number)
    sub_status, can_submit, sub_msg = _evaluate_today_submission_policy(
        ctx=ctx,
        canonical_sub=canonical_today,
    )
    from app.services.arena_service import compute_student_challenge_arena_metrics
    from app.services.points_service import load_active_scoring_config
    from app.services.scoring_service import calculate_coding_active_time_bonus

    exits_used, exits_remaining, arena_status, accumulated_active = (
        compute_student_challenge_arena_metrics(
            db,
            student_id=student.id,
            challenge_id=challenge.id,
            competition_day=challenge.day_number,
            ctx=ctx,
        )
    )
    active_scoring_cfg = load_active_scoring_config(db)
    projected_time_bonus = calculate_coding_active_time_bonus(
        accumulated_active,
        scoring_config=active_scoring_cfg,
        within_window=ctx.is_submission_window_open,
    )
    if exits_used >= MAX_EXITS_PER_CHALLENGE:
        can_submit = False
        sub_msg = f"All {MAX_EXITS_PER_CHALLENGE} unsuccessful coding-arena exits have been used for this challenge."

    return TodayChallengeData(
        available=True,
        reason_code="open",
        competition_status=ctx.status,  # type: ignore[arg-type]
        current_day=ctx.current_day,
        challenge=_challenge_to_public(challenge, comp_settings),
        window=window_info,
        submission_status=sub_status,  # type: ignore[arg-type]
        latest_submission=(
            _submission_to_brief(canonical_today, tz_name=ctx.timezone_name)
            if canonical_today is not None
            else None
        ),
        attempts_count=exits_used,
        submitted_versions_count=counts.get(challenge.day_number, 0),
        exits_used=exits_used,
        exits_remaining=exits_remaining,
        max_exits=MAX_EXITS_PER_CHALLENGE,
        arena_status=arena_status,
        accumulated_active_seconds=accumulated_active,
        projected_time_bonus=projected_time_bonus,
        coding_time_bonus_enabled=bool(active_scoring_cfg.coding_time_bonus_enabled),
        coding_time_bonus_tiers=list(active_scoring_cfg.coding_time_bonus_tiers_json or []),
        can_submit=can_submit,
        submission_message=sub_msg,
    )


def list_student_visible_challenges(
    db: Session,
    *,
    student: Student,
    now_utc: datetime,
    page: int,
    page_size: int,
    difficulty: str | None = None,
    day_status: str | None = None,
    order: str = "desc",
) -> PaginatedStudentChallengesData:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    if ctx.visible_max_date is None or ctx.visible_max_day < 1:
        return PaginatedStudentChallengesData(
            items=[],
            total=0,
            page=page,
            page_size=page_size,
            total_pages=0,
        )

    stmt = select(Challenge).where(
        Challenge.schedule_status == "scheduled",
        Challenge.challenge_date >= comp_settings.start_date,
        Challenge.challenge_date <= ctx.visible_max_date,
    )
    if difficulty is not None:
        stmt = stmt.where(Challenge.difficulty == difficulty)

    if order == "asc":
        stmt = stmt.order_by(Challenge.challenge_date.asc(), Challenge.day_number.asc())
    else:
        stmt = stmt.order_by(Challenge.challenge_date.desc(), Challenge.day_number.desc())

    visible_challenges = list(db.scalars(stmt).all())
    student_subs = list(
        db.scalars(
            select(Submission).where(
                Submission.student_id == student.id,
                Submission.competition_day <= ctx.visible_max_day,
            )
        ).all()
    )
    canonical_by_day, _ = _group_canonical_submissions_by_day(student_subs)

    enriched: list[StudentChallengeListItem] = []
    for ch in visible_challenges:
        canonical_sub = canonical_by_day.get(ch.day_number)
        resolved_state, sub_status, credit = _resolve_visible_day_state(
            day_number=ch.day_number,
            canonical_sub=canonical_sub,
            ctx=ctx,
        )
        if day_status is not None and resolved_state != day_status:
            continue
        enriched.append(
            StudentChallengeListItem(
                challenge=_challenge_to_public(ch, comp_settings),
                day_state=resolved_state,  # type: ignore[arg-type]
                submission_status=sub_status,  # type: ignore[arg-type]
                solving_credit_earned=credit,
            )
        )

    total = len(enriched)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size
    paged_items = enriched[offset : offset + page_size]

    return PaginatedStudentChallengesData(
        items=paged_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_student_visible_challenge_detail(
    db: Session,
    *,
    student: Student,
    challenge_id: str,
    now_utc: datetime,
) -> StudentChallengeDetailData:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    if ctx.visible_max_date is None or ctx.visible_max_day < 1:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Challenge not found.",
        )

    challenge = db.scalar(
        select(Challenge).where(
            Challenge.id == challenge_id,
            Challenge.schedule_status == "scheduled",
            Challenge.challenge_date >= comp_settings.start_date,
            Challenge.challenge_date <= ctx.visible_max_date,
        )
    )
    if challenge is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Challenge not found.",
        )

    day_subs = list(
        db.scalars(
            select(Submission)
            .where(
                Submission.student_id == student.id,
                Submission.competition_day == challenge.day_number,
            )
            .order_by(Submission.attempt_number.desc())
        ).all()
    )
    canonical_by_day, counts = _group_canonical_submissions_by_day(day_subs)
    canonical_sub = canonical_by_day.get(challenge.day_number)

    resolved_state, sub_status, credit = _resolve_visible_day_state(
        day_number=challenge.day_number,
        canonical_sub=canonical_sub,
        ctx=ctx,
    )
    is_today = (
        ctx.status == "active"
        and challenge.challenge_date == ctx.today_local
        and challenge.day_number == ctx.current_day
    )
    can_submit = False
    if is_today:
        _, can_submit, _ = _evaluate_today_submission_policy(
            ctx=ctx,
            canonical_sub=canonical_sub,
        )

    return StudentChallengeDetailData(
        challenge=_challenge_to_public(challenge, comp_settings),
        day_state=resolved_state,  # type: ignore[arg-type]
        submission_status=sub_status,  # type: ignore[arg-type]
        solving_credit_earned=credit,
        can_submit=can_submit,
        attempts_count=counts.get(challenge.day_number, 0),
        latest_submission=(
            _submission_to_brief(canonical_sub, tz_name=ctx.timezone_name)
            if canonical_sub is not None
            else None
        ),
    )


def list_admin_challenges(
    db: Session,
    *,
    day_number: int | None = None,
    challenge_date=None,
    difficulty: str | None = None,
    schedule_status: str | None = None,
    page: int = 1,
    page_size: int = 30,
) -> PaginatedAdminChallengesData:
    """Admin-only view returning all scheduled and future/draft challenges."""
    stmt = select(Challenge)
    count_stmt = select(func.count(Challenge.id))

    filters = []
    if day_number is not None:
        filters.append(Challenge.day_number == day_number)
    if challenge_date is not None:
        filters.append(Challenge.challenge_date == challenge_date)
    if difficulty is not None:
        filters.append(Challenge.difficulty == difficulty)
    if schedule_status is not None:
        filters.append(Challenge.schedule_status == schedule_status)
    else:
        filters.append(Challenge.schedule_status.in_(("scheduled", "draft")))

    for condition in filters:
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = list(
        db.scalars(
            stmt.order_by(Challenge.day_number.asc(), Challenge.pool_order.asc())
            .offset(offset)
            .limit(page_size)
        ).all()
    )

    items = [
        AdminChallengeItem(
            id=ch.id,
            day_number=ch.day_number,
            challenge_date=ch.challenge_date,
            pool_order=ch.pool_order,
            import_batch_id=ch.import_batch_id,
            archived_at=ensure_utc(ch.archived_at) if ch.archived_at else None,
            title=ch.title,
            leetcode_number=ch.leetcode_number,
            slug=ch.slug,
            leetcode_url=ch.leetcode_url,
            difficulty=ch.difficulty,
            topic=ch.topic,
            estimated_time=ch.estimated_time,
            description=ch.summary,
            hint=ch.hint,
            schedule_status=ch.schedule_status,
            internal_notes=ch.internal_notes,
            input_format=ch.input_format or "",
            output_format=ch.output_format or "",
            examples=list(ch.examples_json or []),
            constraints_text=ch.constraints_text or "",
            supported_languages=normalize_enabled_languages(ch.supported_languages_json),
            starter_code=dict(ch.starter_code_json or {}),
            created_at=ensure_utc(ch.created_at),
            updated_at=ensure_utc(ch.updated_at),
            created_by_admin_id=ch.created_by_admin_id,
            updated_by_admin_id=ch.updated_by_admin_id,
        )
        for ch in rows
    ]

    return PaginatedAdminChallengesData(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def list_published_student_announcements(
    db: Session,
) -> list[StudentAnnouncementItem]:
    """Return ONLY published announcements cleanly ordered newest first (excludes drafts & archived)."""
    rows = list(
        db.scalars(
            select(Announcement)
            .where(Announcement.status == "published")
            .order_by(Announcement.published_at.desc(), Announcement.created_at.desc())
        ).all()
    )
    return [
        StudentAnnouncementItem(
            id=row.id,
            title=row.title,
            message=row.message,
            type=row.type,
            published_at=ensure_utc(row.published_at) if row.published_at else None,
        )
        for row in rows
    ]


def update_student_own_profile(
    db: Session,
    *,
    student: Student,
    payload: StudentProfileUpdateRequest,
    now_utc: datetime,
) -> Student:
    if payload.name is not None:
        student.name = payload.name
    if payload.college is not None:
        student.college = payload.college
    if payload.department is not None:
        student.department = payload.department
    if payload.year is not None:
        student.year = payload.year
    if payload.leetcode_username is not None:
        student.leetcode_username = payload.leetcode_username or None
    if payload.avatar_color is not None:
        student.avatar_color = payload.avatar_color
    student.updated_at = ensure_utc(now_utc)
    db.commit()
    db.refresh(student)
    return student
