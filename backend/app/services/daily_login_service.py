from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.time_ist import compute_competition_context, ensure_utc, to_competition_tz
from app.models.competition import CompetitionSettings
from app.models.daily_login import DailyLogin
from app.models.student import Student
from app.models.student_activity import StudentActivity
from app.schemas.competition import DailyLoginData
from app.services.competition_service import load_competition_settings_or_404
from app.services.scoring_service import score_daily_login


def record_daily_login_for_student(
    db: Session,
    *,
    student: Student,
    now_utc: datetime,
    commit: bool = True,
) -> DailyLoginData:
    """
    Idempotently record at most one DailyLogin entry per student per active IST competition day.
    Stage 4 records activity only (awarded_points=0, scoring_config_version=None); scoring happens in Stage 5.
    Safe under concurrent requests via uq_daily_logins_student_day + savepoint recovery.
    """
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    if ctx.status != "active" or not (1 <= ctx.current_day <= ctx.total_days):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Daily login tracking is only available while the competition is active.",
        )

    existing = db.scalar(
        select(DailyLogin).where(
            DailyLogin.student_id == student.id,
            DailyLogin.competition_day == ctx.current_day,
        )
    )
    competition_date = comp_settings.start_date + timedelta(days=ctx.current_day - 1)

    if existing is not None:
        logged_utc = ensure_utc(existing.logged_in_at)
        return DailyLoginData(
            student_id=student.id,
            competition_day=existing.competition_day,
            competition_date=competition_date,
            logged_in_at_utc=logged_utc,
            logged_in_at_ist=to_competition_tz(logged_utc, ctx.timezone_name),
            newly_recorded=False,
            already_recorded=True,
            awarded_points=existing.awarded_points,
        )

    recorded_at_utc = ensure_utc(now_utc)
    login_row = DailyLogin(
        student_id=student.id,
        competition_day=ctx.current_day,
        logged_in_at=recorded_at_utc,
        awarded_points=0,
        scoring_config_version=None,
        is_demo=False,
    )

    newly_recorded = True
    try:
        with db.begin_nested():
            db.add(login_row)
            db.flush()
    except IntegrityError:
        newly_recorded = False
        existing_after_race = db.scalar(
            select(DailyLogin).where(
                DailyLogin.student_id == student.id,
                DailyLogin.competition_day == ctx.current_day,
            )
        )
        if existing_after_race is None:
            raise
        login_row = existing_after_race

    if newly_recorded:
        score_daily_login(
            db,
            daily_login=login_row,
            comp_settings=comp_settings,
        )
        if login_row.awarded_points > 0:
            db.add(
                StudentActivity(
                    student_id=student.id,
                    type="login",
                    title=f"Daily login reward collected (+{login_row.awarded_points} points)",
                    detail=f"Day {login_row.competition_day} daily participation credit recorded",
                    points=login_row.awarded_points,
                    is_demo=False,
                    created_at=recorded_at_utc,
                )
            )

    if commit and newly_recorded:
        db.commit()
        db.refresh(login_row)

    logged_utc = ensure_utc(login_row.logged_in_at)
    return DailyLoginData(
        student_id=student.id,
        competition_day=login_row.competition_day,
        competition_date=competition_date,
        logged_in_at_utc=logged_utc,
        logged_in_at_ist=to_competition_tz(logged_utc, ctx.timezone_name),
        newly_recorded=newly_recorded,
        already_recorded=not newly_recorded,
        awarded_points=login_row.awarded_points,
    )


def record_daily_login_if_active(
    db: Session,
    *,
    student: Student,
    now_utc: datetime,
) -> DailyLoginData | None:
    """Optional auth-integration hook: records daily login only if competition is configured & active."""
    comp_settings = db.scalar(select(CompetitionSettings).limit(1))
    if comp_settings is None:
        return None
    ctx = compute_competition_context(comp_settings, now_utc)
    if ctx.status != "active" or not (1 <= ctx.current_day <= ctx.total_days):
        return None
    return record_daily_login_for_student(
        db,
        student=student,
        now_utc=now_utc,
        commit=False,
    )
