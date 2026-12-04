from datetime import datetime, timedelta
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.arena_config import normalize_enabled_languages
from app.core.rbac import AdminRole
from app.core.time_ist import compute_competition_context, ensure_utc, to_competition_tz
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.coding_session import CodingSession, CodingSessionEvent
from app.models.competition import CompetitionSettings
from app.models.excel_import_batch import ExcelImportBatch
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.admin_management import (
    AdminChallengeCreateRequest,
    AdminChallengeReplaceRequest,
    AdminChallengeUpdateRequest,
    AdminExcelImportBatchItem,
    AdminTruncateProblemsResult,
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
        pool_order=ch.pool_order,
        import_batch_id=ch.import_batch_id,
        archived_at=ensure_utc(ch.archived_at) if ch.archived_at else None,
        title=ch.title,
        leetcode_number=int(ch.leetcode_number or 0),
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


def get_admin_challenge_detail(db: Session, *, challenge_id: str) -> AdminChallengeItem:
    ch = db.get(Challenge, challenge_id)
    if ch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Challenge not found.",
        )
    return _to_admin_challenge_item(ch)


def list_pool_challenges(db: Session) -> list[AdminChallengeItem]:
    rows = list(
        db.scalars(
            select(Challenge)
            .where(Challenge.schedule_status == "pool")
            .order_by(Challenge.pool_order.asc(), Challenge.created_at.asc())
        ).all()
    )
    return [_to_admin_challenge_item(ch) for ch in rows]


def list_excel_import_batches(db: Session, *, limit: int = 25) -> list[AdminExcelImportBatchItem]:
    rows = list(
        db.scalars(
            select(ExcelImportBatch)
            .order_by(ExcelImportBatch.created_at.desc())
            .limit(limit)
        ).all()
    )
    return [
        AdminExcelImportBatchItem(
            id=row.id,
            filename=row.filename,
            admin_name=row.admin_name,
            total_non_empty_rows=row.total_non_empty_rows,
            valid_rows_count=row.valid_rows_count,
            assigned_count=row.assigned_count,
            pooled_count=row.pooled_count,
            replaced_count=row.replaced_count,
            skipped_conflicts_count=row.skipped_conflicts_count,
            skipped_invalid_count=row.skipped_invalid_count,
            missing_slots_remaining=row.missing_slots_remaining,
            summary_message=row.summary_message,
            created_at=ensure_utc(row.created_at),
        )
        for row in rows
    ]


def _next_pool_order(db: Session) -> int:
    cur = int(db.scalar(select(func.coalesce(func.max(Challenge.pool_order), 0))) or 0)
    return cur + 1


def create_admin_challenge(
    db: Session,
    *,
    admin: Admin,
    payload: AdminChallengeCreateRequest,
    now_utc: datetime,
) -> AdminChallengeItem:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)
    authoritative_utc = ensure_utc(now_utc)
    canonical_url, slug = parse_and_validate_leetcode_problem_url(payload.leetcode_url)

    save_pool_only = payload.save_to_pool or payload.schedule_status == "pool"
    target_day: int | None = payload.day_number
    target_date = payload.challenge_date

    if save_pool_only:
        target_day = None
        target_date = None
    elif target_day is None:
        occupied_days = set(
            int(d)
            for d in db.scalars(
                select(Challenge.day_number).where(
                    Challenge.day_number.is_not(None),
                    Challenge.day_number >= 1,
                    Challenge.day_number <= ctx.total_days,
                )
            ).all()
            if d is not None
        )
        open_days = [d for d in range(1, ctx.total_days + 1) if d not in occupied_days]
        if open_days:
            target_day = open_days[0]
            target_date = comp_settings.start_date + timedelta(days=target_day - 1)
        else:
            save_pool_only = True
            target_day = None
            target_date = None
    else:
        if target_day > ctx.total_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Competition day must be between 1 and {ctx.total_days}.",
            )
        expected_date = comp_settings.start_date + timedelta(days=target_day - 1)
        if target_date is None:
            target_date = expected_date
        if (
            target_date < comp_settings.start_date
            or target_date > comp_settings.end_date
            or target_date != expected_date
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Day {target_day} must match configured competition date "
                    f"{expected_date.isoformat()}."
                ),
            )
        existing = db.scalar(
            select(Challenge).where(
                (Challenge.day_number == target_day)
                | (Challenge.challenge_date == target_date)
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Day {target_day} ({target_date.isoformat()}) already has a scheduled challenge.",
            )

    challenge_id = (
        f"pool-{uuid.uuid4().hex[:10]}"
        if save_pool_only or target_day is None
        else (
            f"dec-day-{target_day}"
            if db.get(Challenge, f"dec-day-{target_day}") is None
            else f"day-{target_day}-{uuid.uuid4().hex[:8]}"
        )
    )
    resolved_status = "pool" if save_pool_only else (
        "draft" if payload.schedule_status == "draft" else "scheduled"
    )

    challenge = Challenge(
        id=challenge_id,
        day_number=target_day,
        challenge_date=target_date,
        pool_order=_next_pool_order(db) if resolved_status == "pool" else None,
        title=payload.title,
        leetcode_number=int(payload.leetcode_number or (target_day or 0)),
        slug=slug,
        leetcode_url=canonical_url,
        difficulty=payload.difficulty,
        topic=payload.topic or "General",
        estimated_time=payload.estimated_time or "25 min",
        summary=payload.description,
        hint=payload.hint,
        input_format=(payload.input_format or "").strip(),
        output_format=(payload.output_format or "").strip(),
        examples_json=list(payload.examples) if payload.examples is not None else [],
        constraints_text=(payload.constraints_text or "").strip(),
        supported_languages_json=(
            normalize_enabled_languages(payload.supported_languages)
            if payload.supported_languages is not None
            else None
        ),
        starter_code_json=dict(payload.starter_code) if payload.starter_code is not None else None,
        schedule_status=resolved_status,
        internal_notes=payload.internal_notes,
        created_by_admin_id=admin.id,
        updated_by_admin_id=admin.id,
        created_at=authoritative_utc,
        updated_at=authoritative_utc,
    )
    db.add(challenge)
    db.flush()

    affected = (
        f"Problem Pool • {challenge.title}"
        if target_day is None
        else f"Day {target_day} • {challenge.title}"
    )
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="CHALLENGE_CREATED",
            module="Problem Management",
            affected_record=affected,
            description=(
                f"{admin.name} added challenge '{challenge.title}' "
                + (
                    f"to Problem Pool."
                    if target_day is None
                    else f"for Day {target_day} ({target_date.isoformat()})."
                )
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

    if challenge.day_number is not None and challenge.challenge_date is not None:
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
    if payload.input_format is not None:
        challenge.input_format = payload.input_format.strip()
    if payload.output_format is not None:
        challenge.output_format = payload.output_format.strip()
    if payload.examples is not None:
        challenge.examples_json = list(payload.examples)
    if payload.constraints_text is not None:
        challenge.constraints_text = payload.constraints_text.strip()
    if payload.supported_languages is not None:
        challenge.supported_languages_json = normalize_enabled_languages(payload.supported_languages)
    if payload.starter_code is not None:
        challenge.starter_code_json = dict(payload.starter_code)
    if payload.schedule_status is not None and challenge.day_number is not None:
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
            affected_record=(
                f"Day {challenge.day_number} • {challenge.title}"
                if challenge.day_number is not None
                else f"Pool • {challenge.title}"
            ),
            description=(
                f"{admin.name} updated upcoming challenge '{challenge.title}'."
            ),
        )
    )
    db.commit()
    db.refresh(challenge)
    return _to_admin_challenge_item(challenge)


def replace_upcoming_day_challenge(
    db: Session,
    *,
    day_number: int,
    admin: Admin,
    payload: AdminChallengeReplaceRequest,
    now_utc: datetime,
) -> AdminChallengeItem:
    """
    Safely replace the problem assigned to an upcoming competition day (or populate an open upcoming day).
    If the displaced challenge has historical submissions or coding sessions, archive it without
    breaking foreign-key relationships; otherwise move it back to the Problem Pool.
    """
    if not payload.confirm_replace:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Explicit confirmation (confirm_replace=true) is required to replace a day's problem.",
        )

    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    ctx = compute_competition_context(comp_settings, authoritative_utc)

    if day_number < 1 or day_number > ctx.total_days:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Competition day must be between 1 and {ctx.total_days}.",
        )

    target_date = comp_settings.start_date + timedelta(days=day_number - 1)
    if ctx.status == "completed" or (ctx.status == "active" and target_date <= ctx.today_local):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Active today and past competition days cannot be replaced.",
        )

    displaced = db.scalar(
        select(Challenge).where(Challenge.day_number == day_number).with_for_update()
    )
    displaced_title = displaced.title if displaced else "(Unassigned)"

    # Load replacement from pool BEFORE freeing displaced, or validate inline payload
    pool_ch: Challenge | None = None
    if payload.pool_challenge_id:
        pool_ch = db.scalar(
            select(Challenge)
            .where(Challenge.id == payload.pool_challenge_id)
            .with_for_update()
        )
        if pool_ch is None or pool_ch.schedule_status != "pool":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected pool problem was not found or is already scheduled.",
            )
    else:
        if not (payload.title and payload.difficulty and payload.leetcode_url and payload.description):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Provide either pool_challenge_id or complete problem fields (title, difficulty, leetcode_url, description).",
            )

    # Displace existing day assignment safely without breaking FK constraints
    if displaced is not None:
        sub_count = int(
            db.scalar(
                select(func.count(Submission.id)).where(
                    Submission.challenge_id == displaced.id
                )
            )
            or 0
        )
        sess_count = int(
            db.scalar(
                select(func.count(CodingSession.id)).where(
                    CodingSession.challenge_id == displaced.id
                )
            )
            or 0
        )
        displaced.day_number = None
        displaced.challenge_date = None
        displaced.updated_by_admin_id = admin.id
        displaced.updated_at = authoritative_utc
        if sub_count > 0 or sess_count > 0:
            displaced.schedule_status = "archived"
            displaced.archived_at = authoritative_utc
        else:
            displaced.schedule_status = "pool"
            displaced.pool_order = _next_pool_order(db)
        db.flush()

    if pool_ch is not None:
        pool_ch.day_number = day_number
        pool_ch.challenge_date = target_date
        pool_ch.pool_order = None
        pool_ch.schedule_status = "scheduled"
        pool_ch.updated_by_admin_id = admin.id
        pool_ch.updated_at = authoritative_utc
        new_ch = pool_ch
    else:
        assert payload.leetcode_url and payload.title and payload.difficulty and payload.description
        canonical_url, slug = parse_and_validate_leetcode_problem_url(payload.leetcode_url)
        cid = f"dec-day-{day_number}"
        if db.get(Challenge, cid) is not None:
            cid = f"day-{day_number}-{uuid.uuid4().hex[:8]}"
        new_ch = Challenge(
            id=cid,
            day_number=day_number,
            challenge_date=target_date,
            title=payload.title,
            leetcode_number=day_number,
            slug=slug,
            leetcode_url=canonical_url,
            difficulty=payload.difficulty,
            topic=payload.topic or "General",
            estimated_time=payload.estimated_time or "25 min",
            summary=payload.description,
            hint=payload.hint or "",
            input_format=(payload.input_format or "").strip(),
            output_format=(payload.output_format or "").strip(),
            examples_json=list(payload.examples) if payload.examples is not None else [],
            constraints_text=(payload.constraints_text or "").strip(),
            supported_languages_json=(
                normalize_enabled_languages(payload.supported_languages)
                if payload.supported_languages is not None
                else None
            ),
            starter_code_json=dict(payload.starter_code) if payload.starter_code is not None else None,
            schedule_status="scheduled",
            internal_notes=payload.internal_notes or "",
            created_by_admin_id=admin.id,
            updated_by_admin_id=admin.id,
            created_at=authoritative_utc,
            updated_at=authoritative_utc,
        )
        db.add(new_ch)

    db.flush()
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="CHALLENGE_REPLACED",
            module="Problem Management",
            affected_record=f"Day {day_number} • {new_ch.title}",
            description=(
                f"{admin.name} replaced Day {day_number} ({target_date.isoformat()}) "
                f"problem '{displaced_title}' with '{new_ch.title}'."
            ),
            reason=payload.reason or None,
        )
    )
    db.commit()
    db.refresh(new_ch)
    return _to_admin_challenge_item(new_ch)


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

    if challenge.challenge_date is not None and ctx.status != "upcoming" and challenge.challenge_date <= ctx.today_local:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current and past challenges cannot be deleted.",
        )

    affected = (
        f"Day {challenge.day_number} • {challenge.title}"
        if challenge.day_number is not None
        else f"Pool • {challenge.title}"
    )
    db.delete(challenge)
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="CHALLENGE_DELETED",
            module="Problem Management",
            affected_record=affected,
            description=f"{admin.name} removed unsubmitted challenge '{challenge.title}'.",
        )
    )
    db.commit()


CONFIRM_DELETE_FUTURE_PROBLEMS = "DELETE FUTURE PROBLEMS"
CONFIRM_DELETE_ALL_PROBLEMS = "DELETE ALL PROBLEMS"


def _snapshot_problem_truncate_preserved_counts(db: Session) -> dict[str, int]:
    return {
        "students": int(db.scalar(select(func.count(Student.id))) or 0),
        "admins": int(db.scalar(select(func.count(Admin.id))) or 0),
        "submissions": int(db.scalar(select(func.count(Submission.id))) or 0),
        "coding_sessions": int(db.scalar(select(func.count(CodingSession.id))) or 0),
        "point_transactions": int(db.scalar(select(func.count(PointTransaction.id))) or 0),
        "competition_settings": int(
            db.scalar(select(func.count(CompetitionSettings.id))) or 0
        ),
        "scoring_configs": int(db.scalar(select(func.count(ScoringConfig.id))) or 0),
        "past_and_today_problems": 0,
        "pool_problems": int(
            db.scalar(select(func.count(Challenge.id)).where(Challenge.schedule_status == "pool"))
            or 0
        ),
        "archived_problems": int(
            db.scalar(
                select(func.count(Challenge.id)).where(Challenge.schedule_status == "archived")
            )
            or 0
        ),
    }


def _challenge_has_protected_references(db: Session, challenge_id: str) -> bool:
    has_sub = db.scalar(
        select(Submission.id).where(Submission.challenge_id == challenge_id).limit(1)
    )
    if has_sub is not None:
        return True
    has_sess = db.scalar(
        select(CodingSession.id).where(CodingSession.challenge_id == challenge_id).limit(1)
    )
    if has_sess is not None:
        return True
    has_ev = db.scalar(
        select(CodingSessionEvent.id)
        .where(CodingSessionEvent.challenge_id == challenge_id)
        .limit(1)
    )
    return has_ev is not None


def truncate_future_problems(
    db: Session,
    *,
    admin: Admin,
    confirmation_phrase: str,
    confirm_execute: bool,
    now_utc: datetime,
) -> AdminTruncateProblemsResult:
    """
    Option 1: Delete all problems assigned to future competition days that have not started yet.
    - Preserves today's problem and all past problems.
    - Preserves submissions, scoring, sessions, students, admins, settings, and scoring configs.
    - Archives rather than deletes any future challenge if protected historical references exist.
    """
    if not confirm_execute:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Final confirmation is required to delete future problems.",
        )
    if confirmation_phrase != CONFIRM_DELETE_FUTURE_PROBLEMS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Invalid confirmation phrase. Type '{CONFIRM_DELETE_FUTURE_PROBLEMS}' exactly to proceed."
            ),
        )

    authoritative_utc = ensure_utc(now_utc)
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"
    ctx = compute_competition_context(comp_settings, authoritative_utc)

    try:
        pre_preserved = _snapshot_problem_truncate_preserved_counts(db)
        all_non_archived = list(
            db.scalars(
                select(Challenge)
                .where(Challenge.schedule_status.in_(("scheduled", "draft")))
                .with_for_update()
            ).all()
        )

        future_rows: list[Challenge] = []
        for ch in all_non_archived:
            if ch.day_number is None or ch.challenge_date is None:
                continue
            is_future_day = (
                ch.challenge_date > ctx.today_local and ch.day_number > ctx.current_day
            )
            if is_future_day:
                future_rows.append(ch)

        cleared_days: list[int] = sorted(
            {int(ch.day_number) for ch in future_rows if ch.day_number is not None}
        )
        deleted_count = 0
        archived_count = 0
        for ch in future_rows:
            if _challenge_has_protected_references(db, ch.id):
                ch.schedule_status = "archived"
                ch.day_number = None
                ch.challenge_date = None
                ch.pool_order = None
                ch.archived_at = authoritative_utc
                ch.updated_by_admin_id = admin.id
                ch.updated_at = authoritative_utc
                archived_count += 1
            else:
                db.delete(ch)
                deleted_count += 1

        db.flush()

        # Verify invariants before commit
        post_preserved = _snapshot_problem_truncate_preserved_counts(db)
        post_preserved["past_and_today_problems"] = int(
            db.scalar(
                select(func.count(Challenge.id)).where(
                    Challenge.schedule_status.in_(("scheduled", "draft")),
                    Challenge.day_number.is_not(None),
                    Challenge.challenge_date <= ctx.today_local,
                )
            )
            or 0
        )
        for key in (
            "students",
            "admins",
            "submissions",
            "coding_sessions",
            "point_transactions",
            "competition_settings",
            "scoring_configs",
            "pool_problems",
        ):
            if post_preserved[key] != pre_preserved[key]:
                raise RuntimeError(
                    f"Truncate future problems invariant check failed on '{key}'."
                )

        remaining_future = [
            ch
            for ch in db.scalars(
                select(Challenge).where(
                    Challenge.schedule_status.in_(("scheduled", "draft")),
                    Challenge.day_number.is_not(None),
                    Challenge.challenge_date > ctx.today_local,
                )
            ).all()
            if ch.day_number is not None and ch.day_number > ctx.current_day
        ]
        if remaining_future:
            raise RuntimeError("Post-truncate invariant failed: future problems remain.")

        audit_log = AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="TRUNCATE_FUTURE_PROBLEMS",
            module="Problem Management",
            affected_record=f"Future Problems ({len(cleared_days)} days)",
            description=(
                f"{admin.name} truncated future problems (deleted={deleted_count}, "
                f"archived_referenced={archived_count}, cleared_days={cleared_days}). "
                f"Preserved today & past problems ({post_preserved['past_and_today_problems']}) "
                f"and submissions ({post_preserved['submissions']})."
            ),
            created_at=authoritative_utc,
        )
        db.add(audit_log)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete future problems; all database changes were rolled back cleanly.",
        ) from exc

    summary_message = (
        f"Future problem cleanup complete: {deleted_count} future challenge(s) deleted, "
        f"{archived_count} referenced challenge(s) archived, {len(cleared_days)} future day slot(s) unassigned."
    )
    return AdminTruncateProblemsResult(
        operation="future_problems",
        status="completed",
        executed_at_utc=authoritative_utc,
        executed_at_ist=to_competition_tz(authoritative_utc, tz_name),
        admin_id=admin.id,
        admin_name=admin.name,
        audit_log_id=audit_log.id,
        deleted_count=deleted_count,
        archived_count=archived_count,
        cleared_days=cleared_days,
        preserved_counts=post_preserved,
        post_truncate_verified=True,
        summary_message=summary_message,
    )


def truncate_all_problems(
    db: Session,
    *,
    admin: Admin,
    confirmation_phrase: str,
    confirm_execute: bool,
    now_utc: datetime,
) -> AdminTruncateProblemsResult:
    """
    Option 2: Clear all competition problems (past, current, future, and pool).
    - Preserves submissions, scoring history, coding sessions, students, admins, settings, and scoring config.
    - Archives challenges with historical FK references so no foreign key or submission history breaks,
      while clearing every day slot to Missing / Unassigned and emptying visible problem schedules/pools.
    """
    if not confirm_execute:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Final confirmation is required to delete all problems.",
        )
    if confirmation_phrase != CONFIRM_DELETE_ALL_PROBLEMS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Invalid confirmation phrase. Type '{CONFIRM_DELETE_ALL_PROBLEMS}' exactly to proceed."
            ),
        )

    authoritative_utc = ensure_utc(now_utc)
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    try:
        pre_preserved = _snapshot_problem_truncate_preserved_counts(db)
        candidates = list(
            db.scalars(
                select(Challenge)
                .where(Challenge.schedule_status.in_(("scheduled", "draft", "pool")))
                .with_for_update()
            ).all()
        )
        cleared_days: list[int] = sorted(
            {int(ch.day_number) for ch in candidates if ch.day_number is not None}
        )
        deleted_count = 0
        archived_count = 0

        for ch in candidates:
            if _challenge_has_protected_references(db, ch.id):
                ch.schedule_status = "archived"
                ch.day_number = None
                ch.challenge_date = None
                ch.pool_order = None
                ch.archived_at = authoritative_utc
                ch.updated_by_admin_id = admin.id
                ch.updated_at = authoritative_utc
                archived_count += 1
            else:
                db.delete(ch)
                deleted_count += 1

        db.flush()

        remaining_visible = int(
            db.scalar(
                select(func.count(Challenge.id)).where(
                    Challenge.schedule_status.in_(("scheduled", "draft", "pool"))
                )
            )
            or 0
        )
        if remaining_visible != 0:
            raise RuntimeError(
                "Post-truncate invariant failed: scheduled/draft/pool challenges remain."
            )

        post_preserved = _snapshot_problem_truncate_preserved_counts(db)
        for key in (
            "students",
            "admins",
            "submissions",
            "coding_sessions",
            "point_transactions",
            "competition_settings",
            "scoring_configs",
        ):
            if post_preserved[key] != pre_preserved[key]:
                raise RuntimeError(
                    f"Truncate all problems invariant check failed on '{key}'."
                )

        audit_log = AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="TRUNCATE_ALL_PROBLEMS",
            module="Problem Management",
            affected_record=f"All Competition Problems ({len(cleared_days)} days)",
            description=(
                f"{admin.name} truncated all competition problems (deleted={deleted_count}, "
                f"archived_referenced={archived_count}, cleared_days={cleared_days}). "
                f"Preserved submissions ({post_preserved['submissions']}) and point ledger rows "
                f"({post_preserved['point_transactions']})."
            ),
            created_at=authoritative_utc,
        )
        db.add(audit_log)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete all problems; all database changes were rolled back cleanly.",
        ) from exc

    summary_message = (
        f"All competition problems cleared: {deleted_count} unreferenced problem(s) deleted, "
        f"{archived_count} historically referenced problem(s) archived safely, "
        f"and {len(cleared_days)} day slot(s) reset to Unassigned."
    )
    return AdminTruncateProblemsResult(
        operation="all_problems",
        status="completed",
        executed_at_utc=authoritative_utc,
        executed_at_ist=to_competition_tz(authoritative_utc, tz_name),
        admin_id=admin.id,
        admin_name=admin.name,
        audit_log_id=audit_log.id,
        deleted_count=deleted_count,
        archived_count=archived_count,
        cleared_days=cleared_days,
        preserved_counts=post_preserved,
        post_truncate_verified=True,
        summary_message=summary_message,
    )
