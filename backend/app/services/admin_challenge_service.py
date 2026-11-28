from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.rbac import AdminRole
from app.core.time_ist import compute_competition_context, ensure_utc
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.submission import Submission
from app.schemas.admin_management import (
    AdminChallengeCreateRequest,
    AdminChallengeUpdateRequest,
    parse_and_validate_leetcode_problem_url,
)
from app.schemas.competition import AdminChallengeItem
from app.services.competition_service import load_competition_settings_or_404


def _role_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def _to_admin_challenge_item(ch: Challenge) -> AdminChallengeItem:
    return AdminChallengeItem(
        id=ch.id,
        day_number=ch.day_number,
        challenge_date=ch.challenge_date,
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
        created_at=ensure_utc(ch.created_at),
        updated_at=ensure_utc(ch.updated_at),
        created_by_admin_id=ch.created_by_admin_id,
        updated_by_admin_id=ch.updated_by_admin_id,
    )


def get_admin_challenge_detail(db: Session, *, challenge_id: str) -> AdminChallengeItem:
    ch = db.get(Challenge, challenge_id)
    if ch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Challenge not found.",
        )
    return _to_admin_challenge_item(ch)


def create_admin_challenge(
    db: Session,
    *,
    admin: Admin,
    payload: AdminChallengeCreateRequest,
    now_utc: datetime,
) -> AdminChallengeItem:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    if payload.day_number > ctx.total_days:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Competition day must be between 1 and {ctx.total_days}.",
        )

    expected_date = comp_settings.start_date + timedelta(days=payload.day_number - 1)
    if (
        payload.challenge_date < comp_settings.start_date
        or payload.challenge_date > comp_settings.end_date
        or payload.challenge_date != expected_date
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Day {payload.day_number} must match configured competition date "
                f"{expected_date.isoformat()}."
            ),
        )

    existing = db.scalar(
        select(Challenge).where(
            (Challenge.day_number == payload.day_number)
            | (Challenge.challenge_date == payload.challenge_date)
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Day {payload.day_number} ({payload.challenge_date.isoformat()}) already has a scheduled challenge.",
        )

    canonical_url, slug = parse_and_validate_leetcode_problem_url(payload.leetcode_url)
    challenge = Challenge(
        id=f"dec-day-{payload.day_number}",
        day_number=payload.day_number,
        challenge_date=payload.challenge_date,
        title=payload.title,
        leetcode_number=payload.leetcode_number,
        slug=slug,
        leetcode_url=canonical_url,
        difficulty=payload.difficulty,
        topic=payload.topic,
        estimated_time=payload.estimated_time,
        summary=payload.description,
        hint=payload.hint,
        schedule_status=payload.schedule_status,
        internal_notes=payload.internal_notes,
        created_by_admin_id=admin.id,
        updated_by_admin_id=admin.id,
    )
    db.add(challenge)
    db.flush()

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="CHALLENGE_CREATED",
            module="Problem Management",
            affected_record=f"Day {challenge.day_number} • {challenge.title}",
            description=(
                f"{admin.name} scheduled Day {challenge.day_number} ({challenge.challenge_date.isoformat()}): "
                f"{challenge.title} [{challenge.difficulty}, {challenge.schedule_status}]."
            ),
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Challenge conflicts with an existing competition day or date.",
        ) from exc

    db.refresh(challenge)
    return _to_admin_challenge_item(challenge)


def update_admin_challenge(
    db: Session,
    *,
    challenge_id: str,
    admin: Admin,
    payload: AdminChallengeUpdateRequest,
    now_utc: datetime,
) -> AdminChallengeItem:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    challenge = db.scalar(
        select(Challenge).where(Challenge.id == challenge_id).with_for_update()
    )
    if challenge is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Challenge not found.",
        )

    sub_count = int(
        db.scalar(
            select(func.count(Submission.id)).where(
                Submission.challenge_id == challenge.id
            )
        )
        or 0
    )
    if sub_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Challenges with existing submissions cannot be altered.",
        )

    if ctx.status == "completed" or challenge.challenge_date < ctx.today_local:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Past challenges cannot be edited through standard scheduling endpoints.",
        )

    if challenge.challenge_date == ctx.today_local and ctx.status == "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Today's challenge cannot be edited after the submission window has opened.",
        )

    new_day = payload.day_number if payload.day_number is not None else challenge.day_number
    new_date = (
        payload.challenge_date
        if payload.challenge_date is not None
        else challenge.challenge_date
    )
    if new_day > ctx.total_days:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Competition day must be between 1 and {ctx.total_days}.",
        )
    expected_date = comp_settings.start_date + timedelta(days=new_day - 1)
    if new_date != expected_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Day {new_day} must correspond to {expected_date.isoformat()}.",
        )

    if new_day != challenge.day_number or new_date != challenge.challenge_date:
        conflict = db.scalar(
            select(Challenge.id).where(
                Challenge.id != challenge.id,
                (Challenge.day_number == new_day) | (Challenge.challenge_date == new_date),
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Target competition day or date is already occupied.",
            )

    challenge.day_number = new_day
    challenge.challenge_date = new_date
    if payload.title is not None:
        challenge.title = payload.title
    if payload.leetcode_number is not None:
        challenge.leetcode_number = payload.leetcode_number
    if payload.leetcode_url is not None:
        canonical_url, slug = parse_and_validate_leetcode_problem_url(payload.leetcode_url)
        challenge.leetcode_url = canonical_url
        challenge.slug = slug
    if payload.difficulty is not None:
        challenge.difficulty = payload.difficulty
    if payload.topic is not None:
        challenge.topic = payload.topic
    if payload.estimated_time is not None:
        challenge.estimated_time = payload.estimated_time
    if payload.description is not None:
        challenge.summary = payload.description
    if payload.hint is not None:
        challenge.hint = payload.hint
    if payload.schedule_status is not None:
        challenge.schedule_status = payload.schedule_status
    if payload.internal_notes is not None:
        challenge.internal_notes = payload.internal_notes

    challenge.updated_by_admin_id = admin.id
    challenge.updated_at = ensure_utc(now_utc)

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="CHALLENGE_UPDATED",
            module="Problem Management",
            affected_record=f"Day {challenge.day_number} • {challenge.title}",
            description=(
                f"{admin.name} updated future challenge Day {challenge.day_number} "
                f"({challenge.challenge_date.isoformat()})."
            ),
        )
    )
    db.commit()
    db.refresh(challenge)
    return _to_admin_challenge_item(challenge)


def delete_admin_challenge(
    db: Session,
    *,
    challenge_id: str,
    admin: Admin,
    now_utc: datetime,
) -> None:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    challenge = db.scalar(
        select(Challenge).where(Challenge.id == challenge_id).with_for_update()
    )
    if challenge is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Challenge not found.",
        )

    sub_count = int(
        db.scalar(
            select(func.count(Submission.id)).where(
                Submission.challenge_id == challenge.id
            )
        )
        or 0
    )
    if sub_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Challenges with historical submissions cannot be deleted.",
        )

    if ctx.status != "upcoming" and challenge.challenge_date <= ctx.today_local:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already opened or past challenges cannot be deleted.",
        )

    label = f"Day {challenge.day_number} • {challenge.title}"
    db.delete(challenge)
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="CHALLENGE_DELETED",
            module="Problem Management",
            affected_record=label,
            description=f"{admin.name} deleted unsubmitted future challenge {label}.",
        )
    )
    db.commit()
