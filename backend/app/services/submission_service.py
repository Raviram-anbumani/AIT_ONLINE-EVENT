from datetime import date, datetime, timedelta
import math

from fastapi import HTTPException, status
from sqlalchemy import case, delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.arena_config import LANGUAGE_MAP, MAX_EXITS_PER_CHALLENGE
from app.core.rbac import AdminRole
from app.core.time_ist import (
    compute_competition_context,
    ensure_utc,
    is_within_submission_window,
    to_competition_tz,
)
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.coding_session import CodingSession, CodingSessionEvent
from app.models.notification import Notification
from app.models.point_transaction import PointTransaction
from app.models.student import Student
from app.models.student_activity import StudentActivity
from app.models.submission import Submission
from app.schemas.submission import (
    PROBLEM_SUBMISSION_PATH_RE,
    AdminAcceptSubmissionRequest,
    AdminRejectSubmissionRequest,
    AdminSubmissionItem,
    PaginatedAdminSubmissionsData,
    PaginatedStudentSubmissionsData,
    StudentSubmissionItem,
    StudentSubmitRequest,
    parse_and_validate_leetcode_submission_url,
)
from app.services.competition_service import load_competition_settings_or_404
from app.services.points_service import load_active_scoring_config
from app.services.scoring_service import (
    calculate_time_bonus_from_config,
    resolve_difficulty_points,
    score_accepted_submission,
)


def _role_display_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def _verification_status_label(raw_status: str) -> str:
    if raw_status == "accepted":
        return "ACCEPTED"
    if raw_status == "rejected":
        return "REJECTED"
    if raw_status == "superseded":
        return "SUPERSEDED"
    return "PENDING_REVIEW"


def _resolve_submission_competition_date(
    submission: Submission,
    challenge: Challenge | None,
    comp_settings=None,
) -> date | None:
    if challenge is not None and challenge.challenge_date is not None:
        return challenge.challenge_date
    if (
        comp_settings is not None
        and comp_settings.start_date is not None
        and comp_settings.end_date is not None
        and submission.competition_day >= 1
    ):
        total_days = (comp_settings.end_date - comp_settings.start_date).days + 1
        if submission.competition_day <= total_days:
            return comp_settings.start_date + timedelta(days=int(submission.competition_day) - 1)
    return None


def _to_student_submission_item(
    submission: Submission,
    *,
    challenge: Challenge,
    tz_name: str,
    comp_settings=None,
    scoring_config=None,
) -> StudentSubmissionItem:
    submitted_utc = ensure_utc(submission.submitted_at)
    reviewed_utc = ensure_utc(submission.reviewed_at) if submission.reviewed_at else None

    if submission.status == "accepted":
        exp_diff = int(submission.awarded_difficulty_points or 0)
        exp_time = int(submission.awarded_time_bonus or 0)
    elif submission.status in ("rejected", "superseded"):
        exp_diff = 0
        exp_time = 0
    elif scoring_config is not None and comp_settings is not None:
        exp_diff = resolve_difficulty_points(challenge.difficulty, scoring_config)
        exp_time = calculate_time_bonus_from_config(
            submitted_utc,
            challenge.challenge_date,
            comp_settings=comp_settings,
            scoring_config=scoring_config,
            within_window=bool(submission.within_window),
            active_coding_seconds=(
                int(
                    getattr(submission, "total_time_seconds", 0)
                    or (
                        int(submission.active_solving_seconds or 0)
                        + int(getattr(submission, "exit_modal_seconds", 0) or 0)
                    )
                )
                if submission.submission_mode == "coding_arena"
                else None
            ),
        )
    else:
        exp_diff = 0
        exp_time = 0

    return StudentSubmissionItem(
        id=submission.id,
        challenge_id=submission.challenge_id,
        challenge_title=challenge.title,
        difficulty=challenge.difficulty,
        competition_day=submission.competition_day,
        competition_date=_resolve_submission_competition_date(
            submission, challenge, comp_settings
        ),
        submission_mode=submission.submission_mode or "coding_arena",  # type: ignore[arg-type]
        coding_session_id=submission.coding_session_id,
        programming_language=submission.programming_language,
        source_code=submission.source_code,
        attempt_number=submission.attempt_number,
        status=submission.status,  # type: ignore[arg-type]
        verification_status=_verification_status_label(submission.status),  # type: ignore[arg-type]
        is_latest=bool(getattr(submission, "is_latest", True)),
        superseded_by_id=getattr(submission, "superseded_by_id", None),
        submitted_at=submitted_utc,
        submitted_at_ist=to_competition_tz(submitted_utc, tz_name),
        within_window=submission.within_window,
        active_solving_seconds=int(submission.active_solving_seconds or 0),
        exit_modal_seconds=int(getattr(submission, "exit_modal_seconds", 0) or 0),
        total_time_seconds=int(
            getattr(submission, "total_time_seconds", 0)
            or (
                int(submission.active_solving_seconds or 0)
                + int(getattr(submission, "exit_modal_seconds", 0) or 0)
            )
        ),
        elapsed_seconds_at_submit=int(submission.elapsed_seconds_at_submit or 0),
        exit_count_at_submit=int(submission.exit_count_at_submit or 0),
        reviewed_at=reviewed_utc,
        reviewed_at_ist=(
            to_competition_tz(reviewed_utc, tz_name) if reviewed_utc is not None else None
        ),
        rejection_reason=(
            submission.rejection_reason if submission.status == "rejected" else None
        ),
        awarded_difficulty_points=submission.awarded_difficulty_points,
        awarded_time_bonus=submission.awarded_time_bonus,
        expected_difficulty_points=exp_diff,
        expected_time_bonus=exp_time,
        expected_solve_total=exp_diff + exp_time,
        scoring_config_version=submission.scoring_config_version,
    )


def _to_admin_submission_item(
    submission: Submission,
    *,
    tz_name: str,
    comp_settings=None,
    scoring_config=None,
    exits_used: int | None = None,
    version_count: int = 1,
) -> AdminSubmissionItem:
    submitted_utc = ensure_utc(submission.submitted_at)
    reviewed_utc = ensure_utc(submission.reviewed_at) if submission.reviewed_at else None

    if submission.status == "accepted":
        exp_diff = int(submission.awarded_difficulty_points or 0)
        exp_time = int(submission.awarded_time_bonus or 0)
    elif submission.status in ("rejected", "superseded"):
        exp_diff = 0
        exp_time = 0
    elif scoring_config is not None and comp_settings is not None:
        exp_diff = resolve_difficulty_points(submission.challenge.difficulty, scoring_config)
        exp_time = calculate_time_bonus_from_config(
            submitted_utc,
            submission.challenge.challenge_date,
            comp_settings=comp_settings,
            scoring_config=scoring_config,
            within_window=bool(submission.within_window),
            active_coding_seconds=(
                int(
                    getattr(submission, "total_time_seconds", 0)
                    or (
                        int(submission.active_solving_seconds or 0)
                        + int(getattr(submission, "exit_modal_seconds", 0) or 0)
                    )
                )
                if submission.submission_mode == "coding_arena"
                else None
            ),
        )
    else:
        exp_diff = 0
        exp_time = 0

    session = getattr(submission, "coding_session", None)
    ev_list: list[dict] = []
    if session is not None and getattr(session, "events", None):
        for ev in session.events:
            ev_list.append(
                {
                    "id": ev.id,
                    "event_type": ev.event_type,
                    "event_timestamp": ensure_utc(ev.event_timestamp).isoformat(),
                    "event_timestamp_ist": to_competition_tz(
                        ev.event_timestamp, tz_name
                    ).isoformat(),
                    "elapsed_seconds": int(ev.elapsed_seconds_snapshot or 0),
                    "active_seconds": int(ev.active_seconds_snapshot or 0),
                    "metadata": ev.metadata_json,
                }
            )

    resolved_exits_used = (
        exits_used
        if exits_used is not None
        else int(submission.exit_count_at_submit or 0)
    )
    resolved_exits_remaining = max(0, MAX_EXITS_PER_CHALLENGE - resolved_exits_used)

    return AdminSubmissionItem(
        id=submission.id,
        student_id=submission.student_id,
        student_name=submission.student.name,
        student_reg_no=submission.student.reg_no,
        leetcode_username=submission.leetcode_username,
        challenge_id=submission.challenge_id,
        challenge_title=submission.challenge.title,
        challenge_leetcode_url=submission.challenge.leetcode_url,
        difficulty=submission.challenge.difficulty,
        competition_day=submission.competition_day,
        competition_date=_resolve_submission_competition_date(
            submission, submission.challenge, comp_settings
        ),
        submission_mode=submission.submission_mode or "leetcode_url",  # type: ignore[arg-type]
        coding_session_id=submission.coding_session_id,
        programming_language=submission.programming_language,
        source_code=submission.source_code,
        submission_url=submission.submission_url,
        leetcode_submission_id=submission.leetcode_submission_id,
        attempt_number=submission.attempt_number,
        status=submission.status,  # type: ignore[arg-type]
        verification_status=_verification_status_label(submission.status),  # type: ignore[arg-type]
        is_latest=bool(getattr(submission, "is_latest", True)),
        superseded_by_id=getattr(submission, "superseded_by_id", None),
        version_count=max(1, int(version_count or 1)),
        submitted_at=submitted_utc,
        submitted_at_ist=to_competition_tz(submitted_utc, tz_name),
        within_window=submission.within_window,
        window_override_approved=submission.window_override_approved,
        active_solving_seconds=int(submission.active_solving_seconds or 0),
        exit_modal_seconds=int(getattr(submission, "exit_modal_seconds", 0) or 0),
        total_time_seconds=int(
            getattr(submission, "total_time_seconds", 0)
            or (
                int(submission.active_solving_seconds or 0)
                + int(getattr(submission, "exit_modal_seconds", 0) or 0)
            )
        ),
        elapsed_seconds_at_submit=int(submission.elapsed_seconds_at_submit or 0),
        exit_count_at_submit=int(submission.exit_count_at_submit or 0),
        student_exits_used=resolved_exits_used,
        student_exits_remaining=resolved_exits_remaining,
        session_started_at=(
            ensure_utc(session.started_at)
            if session is not None and session.started_at is not None
            else None
        ),
        session_ended_at=(
            ensure_utc(session.ended_at)
            if session is not None and session.ended_at is not None
            else None
        ),
        proctoring_events=ev_list,
        reviewed_at=reviewed_utc,
        reviewed_at_ist=(
            to_competition_tz(reviewed_utc, tz_name) if reviewed_utc is not None else None
        ),
        reviewed_by_admin_id=submission.reviewed_by_admin_id,
        reviewed_by_admin_name=(
            submission.reviewed_by_admin.name if submission.reviewed_by_admin else None
        ),
        rejection_reason=submission.rejection_reason,
        reviewer_note=submission.reviewer_note,
        awarded_difficulty_points=submission.awarded_difficulty_points,
        awarded_time_bonus=submission.awarded_time_bonus,
        expected_difficulty_points=exp_diff,
        expected_time_bonus=exp_time,
        expected_solve_total=exp_diff + exp_time,
        scoring_config_version=submission.scoring_config_version,
    )


def submit_daily_challenge(
    db: Session,
    *,
    student: Student,
    payload: StudentSubmitRequest,
    now_utc: datetime,
) -> StudentSubmissionItem:
    """
    Create a pending submission for today's active scheduled challenge.
    Enforces IST submission window [00:00:00, next_day 00:00:00), future confidentiality,
    unique LeetCode submission ID, single pending attempt policy, and accepted-day lock.
    No points are calculated or awarded in Stage 4.
    """
    if student.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your student account has been suspended.",
        )

    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    ctx = compute_competition_context(comp_settings, authoritative_utc)

    if ctx.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Competition is not active; submissions are closed.",
        )

    canonical_url, lc_sub_id = parse_and_validate_leetcode_submission_url(
        payload.submission_url
    )

    challenge = db.scalar(
        select(Challenge).where(
            Challenge.id == payload.challenge_id,
            Challenge.schedule_status == "scheduled",
            Challenge.challenge_date >= comp_settings.start_date,
            Challenge.challenge_date <= comp_settings.end_date,
        )
    )
    # Future or draft or nonexistent challenges return an identical 404 to prevent ID enumeration.
    if challenge is None or challenge.challenge_date > ctx.today_local:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Challenge not found or not available.",
        )

    if challenge.challenge_date < ctx.today_local:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The submission window for this past challenge has closed.",
        )

    if not ctx.is_submission_window_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Today's submission window is currently closed.",
        )

    from urllib.parse import urlsplit

    slug_match = PROBLEM_SUBMISSION_PATH_RE.match(urlsplit(canonical_url).path)
    if slug_match is not None:
        submitted_slug = slug_match.group("slug").lower()
        if submitted_slug != challenge.slug.lower():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Submission URL belongs to '{submitted_slug}', not today's challenge "
                    f"('{challenge.slug}')."
                ),
            )

    resolved_lc_username = (
        payload.leetcode_username
        if payload.leetcode_username
        else (student.leetcode_username or "")
    )
    if not resolved_lc_username:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="LeetCode username is required for submission.",
        )

    existing_attempts = list(
        db.scalars(
            select(Submission)
            .where(
                Submission.student_id == student.id,
                Submission.competition_day == challenge.day_number,
            )
            .order_by(Submission.attempt_number.asc())
            .with_for_update()
        ).all()
    )

    if any(sub.status == "accepted" for sub in existing_attempts):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your submission for this competition day has already been accepted.",
        )

    if any(sub.status == "pending" for sub in existing_attempts):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a pending submission awaiting verification for today.",
        )

    duplicate_lc_sub = db.scalar(
        select(Submission.id).where(Submission.leetcode_submission_id == lc_sub_id)
    )
    if duplicate_lc_sub is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This LeetCode submission ID has already been submitted.",
        )

    next_attempt = (
        max((sub.attempt_number for sub in existing_attempts), default=0) + 1
    )

    for prev in existing_attempts:
        prev.is_latest = False

    submission = Submission(
        student_id=student.id,
        challenge_id=challenge.id,
        competition_day=challenge.day_number,
        leetcode_username=resolved_lc_username,
        submission_url=canonical_url,
        leetcode_submission_id=lc_sub_id,
        status="pending",
        is_latest=True,
        superseded_by_id=None,
        accepted_day_lock=None,
        submitted_at=authoritative_utc,
        within_window=True,
        window_override_approved=False,
        attempt_number=next_attempt,
        awarded_difficulty_points=0,
        awarded_time_bonus=0,
        scoring_config_version=None,
        is_demo=False,
    )
    db.add(submission)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conflicting submission detected. Please refresh and check your submission status.",
        ) from exc

    db.refresh(submission)
    return _to_student_submission_item(
        submission,
        challenge=challenge,
        tz_name=ctx.timezone_name,
    )


def list_student_submissions(
    db: Session,
    *,
    student: Student,
    page: int = 1,
    page_size: int = 20,
    submission_status: str | None = None,
    challenge_date: date | None = None,
    order: str = "desc",
) -> PaginatedStudentSubmissionsData:
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    base_stmt = (
        select(Submission)
        .join(Submission.challenge)
        .options(joinedload(Submission.challenge))
        .where(Submission.student_id == student.id)
    )
    count_stmt = (
        select(func.count(Submission.id))
        .select_from(Submission)
        .join(Submission.challenge)
        .where(Submission.student_id == student.id)
    )

    if submission_status is not None:
        base_stmt = base_stmt.where(Submission.status == submission_status)
        count_stmt = count_stmt.where(Submission.status == submission_status)

    if challenge_date is not None:
        base_stmt = base_stmt.where(Challenge.challenge_date == challenge_date)
        count_stmt = count_stmt.where(Challenge.challenge_date == challenge_date)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    if order == "asc":
        order_clauses = (Submission.submitted_at.asc(), Submission.attempt_number.asc())
    else:
        order_clauses = (Submission.submitted_at.desc(), Submission.attempt_number.desc())

    rows = list(
        db.scalars(base_stmt.order_by(*order_clauses).offset(offset).limit(page_size)).all()
    )
    items = [
        _to_student_submission_item(
            row,
            challenge=row.challenge,
            tz_name=tz_name,
            comp_settings=comp_settings,
        )
        for row in rows
    ]
    return PaginatedStudentSubmissionsData(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_student_submission_detail(
    db: Session,
    *,
    student: Student,
    submission_id: str,
) -> StudentSubmissionItem:
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    submission = db.scalar(
        select(Submission)
        .options(joinedload(Submission.challenge))
        .where(
            Submission.id == submission_id,
            Submission.student_id == student.id,
        )
    )
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    return _to_student_submission_item(
        submission,
        challenge=submission.challenge,
        tz_name=tz_name,
        comp_settings=comp_settings,
    )


def list_admin_submissions(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    submission_status: str | None = None,
    challenge_date: date | None = None,
    challenge_id: str | None = None,
    include_history: bool = False,
    sort: str = "oldest_pending",
) -> PaginatedAdminSubmissionsData:
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    base_stmt = (
        select(Submission)
        .join(Submission.challenge)
        .options(
            joinedload(Submission.student),
            joinedload(Submission.challenge),
            joinedload(Submission.reviewed_by_admin),
            joinedload(Submission.coding_session).joinedload(CodingSession.events),
        )
    )
    count_stmt = (
        select(func.count(Submission.id))
        .select_from(Submission)
        .join(Submission.challenge)
    )

    if not include_history:
        base_stmt = base_stmt.where(
            Submission.is_latest.is_(True),
            Submission.status != "superseded",
        )
        count_stmt = count_stmt.where(
            Submission.is_latest.is_(True),
            Submission.status != "superseded",
        )

    if submission_status is not None:
        base_stmt = base_stmt.where(Submission.status == submission_status)
        count_stmt = count_stmt.where(Submission.status == submission_status)

    if challenge_date is not None:
        base_stmt = base_stmt.where(Challenge.challenge_date == challenge_date)
        count_stmt = count_stmt.where(Challenge.challenge_date == challenge_date)

    if challenge_id is not None:
        base_stmt = base_stmt.where(Submission.challenge_id == challenge_id)
        count_stmt = count_stmt.where(Submission.challenge_id == challenge_id)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    pending_priority = case((Submission.status == "pending", 0), else_=1)
    if sort == "newest":
        order_clauses = (Submission.submitted_at.desc(), Submission.id.desc())
    elif sort == "oldest":
        order_clauses = (Submission.submitted_at.asc(), Submission.id.asc())
    else:  # "oldest_pending" default
        order_clauses = (pending_priority.asc(), Submission.submitted_at.asc(), Submission.id.asc())

    rows = list(
        db.scalars(base_stmt.order_by(*order_clauses).offset(offset).limit(page_size))
        .unique()
        .all()
    )
    active_cfg = load_active_scoring_config(db)

    exits_lookup: dict[tuple[str, str], int] = {}
    version_count_lookup: dict[tuple[str, int], int] = {}
    if rows:
        stu_ids = {r.student_id for r in rows}
        exit_rows = db.execute(
            select(
                CodingSession.student_id,
                CodingSession.challenge_id,
                func.count(CodingSession.id),
            )
            .where(
                CodingSession.student_id.in_(stu_ids),
                CodingSession.status == "EXITED_UNSUCCESSFUL",
            )
            .group_by(CodingSession.student_id, CodingSession.challenge_id)
        ).all()
        for sid, cid, cnt in exit_rows:
            exits_lookup[(sid, cid)] = int(cnt or 0)

        ver_rows = db.execute(
            select(
                Submission.student_id,
                Submission.competition_day,
                func.count(Submission.id),
            )
            .where(Submission.student_id.in_(stu_ids))
            .group_by(Submission.student_id, Submission.competition_day)
        ).all()
        for sid, day_num, cnt in ver_rows:
            version_count_lookup[(sid, int(day_num))] = int(cnt or 1)

    items = [
        _to_admin_submission_item(
            row,
            tz_name=tz_name,
            comp_settings=comp_settings,
            scoring_config=active_cfg,
            exits_used=exits_lookup.get((row.student_id, row.challenge_id), 0),
            version_count=version_count_lookup.get((row.student_id, row.competition_day), 1),
        )
        for row in rows
    ]
    return PaginatedAdminSubmissionsData(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def list_admin_submission_history(
    db: Session,
    *,
    submission_id: str,
) -> list[AdminSubmissionItem]:
    """Return every immutable submission version for the same student and competition day."""
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    anchor = db.scalar(
        select(Submission).where(Submission.id == submission_id)
    )
    if anchor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    rows = list(
        db.scalars(
            select(Submission)
            .options(
                joinedload(Submission.student),
                joinedload(Submission.challenge),
                joinedload(Submission.reviewed_by_admin),
                joinedload(Submission.coding_session).joinedload(CodingSession.events),
            )
            .where(
                Submission.student_id == anchor.student_id,
                Submission.competition_day == anchor.competition_day,
            )
            .order_by(Submission.attempt_number.desc(), Submission.submitted_at.desc())
        )
        .unique()
        .all()
    )
    exits_used = int(
        db.scalar(
            select(func.count(CodingSession.id)).where(
                CodingSession.student_id == anchor.student_id,
                CodingSession.challenge_id == anchor.challenge_id,
                CodingSession.status == "EXITED_UNSUCCESSFUL",
            )
        )
        or 0
    )
    active_cfg = load_active_scoring_config(db)
    total_versions = len(rows)
    return [
        _to_admin_submission_item(
            row,
            tz_name=tz_name,
            comp_settings=comp_settings,
            scoring_config=active_cfg,
            exits_used=exits_used,
            version_count=total_versions,
        )
        for row in rows
    ]


def get_admin_submission_detail(
    db: Session,
    *,
    submission_id: str,
) -> AdminSubmissionItem:
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    submission = db.scalar(
        select(Submission)
        .options(
            joinedload(Submission.student),
            joinedload(Submission.challenge),
            joinedload(Submission.reviewed_by_admin),
            joinedload(Submission.coding_session).joinedload(CodingSession.events),
        )
        .where(Submission.id == submission_id)
    )
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )
    exits_used = int(
        db.scalar(
            select(func.count(CodingSession.id)).where(
                CodingSession.student_id == submission.student_id,
                CodingSession.challenge_id == submission.challenge_id,
                CodingSession.status == "EXITED_UNSUCCESSFUL",
            )
        )
        or 0
    )
    version_count = int(
        db.scalar(
            select(func.count(Submission.id)).where(
                Submission.student_id == submission.student_id,
                Submission.competition_day == submission.competition_day,
            )
        )
        or 1
    )
    active_cfg = load_active_scoring_config(db)
    return _to_admin_submission_item(
        submission,
        tz_name=tz_name,
        comp_settings=comp_settings,
        scoring_config=active_cfg,
        exits_used=exits_used,
        version_count=version_count,
    )


def accept_submission(
    db: Session,
    *,
    submission_id: str,
    admin: Admin,
    payload: AdminAcceptSubmissionRequest | None,
    now_utc: datetime,
) -> AdminSubmissionItem:
    """
    Atomically verify and accept a pending submission.
    Preserves original submitted_at, enforces unique accepted submission per student/day,
    blocks future/invalid submissions, records AuditLog, and leaves scoring to Stage 5.
    """
    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    ctx = compute_competition_context(comp_settings, authoritative_utc)

    submission = db.scalar(
        select(Submission)
        .options(joinedload(Submission.challenge), joinedload(Submission.student))
        .where(Submission.id == submission_id)
        .with_for_update()
    )
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    if submission.status == "superseded":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This submission has been superseded by a newer version and cannot be accepted.",
        )
    if submission.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only pending submissions can be accepted; current status is '{submission.status}'.",
        )

    challenge = submission.challenge
    submitted_utc = ensure_utc(submission.submitted_at)
    expected_date = comp_settings.start_date + timedelta(days=submission.competition_day - 1)

    if (
        challenge.schedule_status != "scheduled"
        or challenge.day_number != submission.competition_day
        or challenge.challenge_date != expected_date
        or challenge.challenge_date > ctx.today_local
        or submitted_utc > authoritative_utc
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot accept a future-dated or unscheduled submission.",
        )

    override_applied = False
    override_reason = payload.override_reason if payload is not None else None
    if not submission.window_override_approved:
        valid_time = is_within_submission_window(
            submitted_utc,
            challenge.challenge_date,
            window_start=comp_settings.submission_window_start,
            window_end=comp_settings.submission_window_end,
            tz_name=comp_settings.timezone,
        )
        if not submission.within_window or not valid_time:
            if payload is not None and payload.confirm_out_of_window_override:
                if admin.role != AdminRole.SUPER_ADMIN.value:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Only Super Admins may override out-of-window submissions.",
                    )
                effective_reason = override_reason or payload.reviewer_note
                if not effective_reason or len(effective_reason.strip()) < 3:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail="Out-of-window override requires a justification reason.",
                    )
                override_applied = True
                override_reason = effective_reason.strip()
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot accept an out-of-window submission without explicit override approval.",
                )

    already_accepted = db.scalar(
        select(Submission.id).where(
            Submission.student_id == submission.student_id,
            Submission.competition_day == submission.competition_day,
            Submission.status == "accepted",
        )
    )
    if already_accepted is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An accepted submission already exists for this student on this competition day.",
        )

    reviewer_note = (
        override_reason
        if override_applied and not (payload and payload.reviewer_note)
        else (payload.reviewer_note if payload is not None else None)
    )
    try:
        cas_values = {
            "status": "accepted",
            "accepted_day_lock": submission.competition_day,
            "reviewed_at": authoritative_utc,
            "reviewed_by_admin_id": admin.id,
            "reviewer_note": reviewer_note,
            "updated_at": authoritative_utc,
        }
        if override_applied:
            cas_values["window_override_approved"] = True
        cas = db.execute(
            update(Submission)
            .where(
                Submission.id == submission.id,
                Submission.status == "pending",
            )
            .values(**cas_values)
        )
        if cas.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Submission was already reviewed concurrently.",
            )

        db.flush()
        submission.status = "accepted"
        score_summary = score_accepted_submission(
            db,
            submission=submission,
            comp_settings=comp_settings,
            ctx=ctx,
            awarded_at_utc=authoritative_utc,
        )

        db.execute(
            update(Submission)
            .where(Submission.id == submission.id)
            .values(
                awarded_difficulty_points=score_summary["difficulty_points"],
                awarded_time_bonus=score_summary["time_bonus_points"],
                scoring_config_version=score_summary["scoring_config_version"],
            )
        )

        # Lock any open CodingSession rows for this student & challenge as COMPLETED_ACCEPTED
        open_sessions = list(
            db.scalars(
                select(CodingSession).where(
                    CodingSession.student_id == submission.student_id,
                    CodingSession.challenge_id == submission.challenge_id,
                    CodingSession.status.in_(("READY", "ACTIVE", "PAUSED")),
                )
            ).all()
        )
        for open_sess in open_sessions:
            open_sess.status = "COMPLETED_ACCEPTED"
            open_sess.last_active_resume_at = None
            open_sess.ended_at = authoritative_utc
            db.add(
                CodingSessionEvent(
                    session_id=open_sess.id,
                    student_id=submission.student_id,
                    challenge_id=submission.challenge_id,
                    event_type="COMPLETED_ACCEPTED",
                    event_timestamp=authoritative_utc,
                    elapsed_seconds_snapshot=int(open_sess.total_elapsed_seconds or 0),
                    active_seconds_snapshot=int(open_sess.active_duration_seconds or 0),
                    metadata_json={"accepted_submission_id": submission.id},
                )
            )

        # Cleanly supersede any older pending versions for this student+day
        db.execute(
            update(Submission)
            .where(
                Submission.student_id == submission.student_id,
                Submission.competition_day == submission.competition_day,
                Submission.status == "pending",
                Submission.id != submission.id,
            )
            .values(
                status="superseded",
                is_latest=False,
                superseded_by_id=submission.id,
                accepted_day_lock=None,
                reviewed_at=authoritative_utc,
                reviewed_by_admin_id=admin.id,
                rejection_reason=(
                    f"Superseded by accepted submission v{submission.attempt_number}."
                ),
                updated_at=authoritative_utc,
            )
        )

        role_label = _role_display_label(admin.role)
        db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=role_label,
                action="SUBMISSION_ACCEPTED",
                module="Submissions",
                affected_record=submission.id,
                description=(
                    f"{admin.name} accepted Day {submission.competition_day} submission "
                    f"(attempt #{submission.attempt_number}) for {submission.student.reg_no} "
                    f"(+{score_summary['difficulty_points']} problem, +{score_summary['time_bonus_points']} coding-time bonus)."
                ),
                reason=reviewer_note,
            )
        )
        total_day_pts = (
            score_summary["difficulty_points"] + score_summary["time_bonus_points"]
        )
        db.add(
            Notification(
                student_id=submission.student_id,
                type="accepted",
                title=f"Day {submission.competition_day} solution accepted (+{total_day_pts} pts).",
                message=(
                    f"{submission.challenge.title} (+{score_summary['difficulty_points']} problem, "
                    f"+{score_summary['time_bonus_points']} active-time bonus) verified and credited."
                ),
                link="/calendar",
                is_read=False,
                is_demo=False,
                created_at=authoritative_utc,
            )
        )
        db.add(
            StudentActivity(
                student_id=submission.student_id,
                type="accepted",
                title=(
                    f"Day {submission.competition_day} challenge accepted "
                    f"(+{score_summary['difficulty_points']} problem, +{score_summary['time_bonus_points']} active-time bonus)"
                ),
                detail=f"{submission.challenge.title} verified",
                points=total_day_pts,
                is_demo=False,
                created_at=authoritative_utc,
            )
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An accepted submission already exists for this student on this competition day.",
        ) from exc
    except Exception:
        db.rollback()
        raise

    db.expire_all()
    return get_admin_submission_detail(db, submission_id=submission_id)


def undo_accept_submission(
    db: Session,
    *,
    submission_id: str,
    admin: Admin,
    now_utc: datetime,
) -> AdminSubmissionItem:
    """
    Atomically revert an accepted submission back to pending review:
    - Clears accepted_day_lock, reviewed_at, reviewed_by_admin_id, and awarded points
    - Deletes only the difficulty/time_bonus/manual_adjustment PointTransaction rows
      for this submission so totals/breakdowns stay accurate and re-accepting works cleanly
    - Unlocks COMPLETED_ACCEPTED CodingSession rows back to PAUSED (preserving ended_at
      so timers stay frozen until student re-enters)
    - Preserves all code snapshots, submission history, and telemetry logs
    - Writes an AuditLog entry with action='undo_accept'
    """
    _ = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    submission = db.scalar(
        select(Submission)
        .options(joinedload(Submission.challenge), joinedload(Submission.student))
        .where(Submission.id == submission_id)
        .with_for_update()
    )
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )
    if submission.status != "accepted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only accepted submissions can be undone.",
        )

    prev_diff = int(submission.awarded_difficulty_points or 0)
    prev_time = int(submission.awarded_time_bonus or 0)
    prev_total = prev_diff + prev_time

    try:
        cas = db.execute(
            update(Submission)
            .where(
                Submission.id == submission.id,
                Submission.status == "accepted",
            )
            .values(
                status="pending",
                accepted_day_lock=None,
                reviewed_at=None,
                reviewed_by_admin_id=None,
                reviewer_note=None,
                awarded_difficulty_points=0,
                awarded_time_bonus=0,
                scoring_config_version=None,
                updated_at=authoritative_utc,
            )
        )
        if cas.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Submission status changed concurrently. Please refresh.",
            )

        db.execute(
            delete(PointTransaction).where(
                PointTransaction.related_submission_id == submission.id,
                PointTransaction.transaction_type.in_(
                    ("challenge_difficulty", "time_bonus", "manual_adjustment")
                ),
            )
        )

        # Unlock any COMPLETED_ACCEPTED CodingSession rows back to cleanly paused (timers stay frozen)
        locked_sessions = list(
            db.scalars(
                select(CodingSession).where(
                    CodingSession.student_id == submission.student_id,
                    CodingSession.challenge_id == submission.challenge_id,
                    CodingSession.status == "COMPLETED_ACCEPTED",
                )
            ).all()
        )
        for sess in locked_sessions:
            sess.status = "PAUSED"
            sess.last_active_resume_at = None
            sess.last_heartbeat_at = None
            if sess.ended_at is None:
                sess.ended_at = authoritative_utc

        role_label = _role_display_label(admin.role)
        db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=role_label,
                action="undo_accept",
                module="Submissions",
                affected_record=submission.id,
                description=(
                    f"{admin.name} reverted acceptance on Day {submission.competition_day} submission "
                    f"(attempt #{submission.attempt_number}) for {submission.student.reg_no} "
                    f"(deducted {prev_total} pts: {prev_diff} problem, {prev_time} time bonus)."
                ),
                reason=f"previous_points={prev_total}",
            )
        )
        db.add(
            Notification(
                student_id=submission.student_id,
                type="info",
                title=f"Day {submission.competition_day} submission moved back to Pending Review.",
                message=(
                    f"{submission.challenge.title} acceptance was reverted by an administrator. "
                    f"{prev_total} points were deducted and the challenge is unlocked."
                ),
                link="/today",
                is_read=False,
                is_demo=False,
                created_at=authoritative_utc,
            )
        )
        db.commit()
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise

    return get_admin_submission_detail(db, submission_id=submission.id)


def reject_submission(
    db: Session,
    *,
    submission_id: str,
    admin: Admin,
    payload: AdminRejectSubmissionRequest,
    now_utc: datetime,
) -> AdminSubmissionItem:
    """
    Atomically reject a pending submission with a mandatory student-visible rejection_reason.
    Preserves original submitted_at and retains rejected attempt permanently in history.
    """
    load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)

    submission = db.scalar(
        select(Submission)
        .options(joinedload(Submission.challenge), joinedload(Submission.student))
        .where(Submission.id == submission_id)
        .with_for_update()
    )
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )

    if submission.status == "superseded":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This submission has been superseded by a newer version and cannot be rejected.",
        )
    if submission.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only pending submissions can be rejected; current status is '{submission.status}'.",
        )

    cas = db.execute(
        update(Submission)
        .where(
            Submission.id == submission.id,
            Submission.status == "pending",
        )
        .values(
            status="rejected",
            accepted_day_lock=None,
            reviewed_at=authoritative_utc,
            reviewed_by_admin_id=admin.id,
            rejection_reason=payload.rejection_reason,
            reviewer_note=payload.reviewer_note,
            updated_at=authoritative_utc,
        )
    )
    if cas.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submission was already reviewed concurrently.",
        )

    role_label = _role_display_label(admin.role)
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=role_label,
            action="SUBMISSION_REJECTED",
            module="Submissions",
            affected_record=submission.id,
            description=(
                f"{admin.name} rejected Day {submission.competition_day} submission "
                f"(attempt #{submission.attempt_number}) for {submission.student.reg_no}."
            ),
            reason=payload.rejection_reason,
        )
    )
    exits_used = int(
        db.scalar(
            select(func.count(CodingSession.id)).where(
                CodingSession.student_id == submission.student_id,
                CodingSession.challenge_id == submission.challenge_id,
                CodingSession.status == "EXITED_UNSUCCESSFUL",
            )
        )
        or 0
    )
    exits_remaining = max(0, MAX_EXITS_PER_CHALLENGE - exits_used)
    retry_note = (
        "All 5 coding-arena exits have been used for this challenge."
        if exits_remaining == 0
        else (
            f"Rejection does not consume an exit attempt ({exits_remaining} of "
            f"{MAX_EXITS_PER_CHALLENGE} exit attempts remaining)."
        )
    )

    db.add(
        Notification(
            student_id=submission.student_id,
            type="rejected",
            title=f"Day {submission.competition_day} submission rejected.",
            message=(
                f"{submission.challenge.title} (version #{submission.attempt_number}) was rejected: "
                f"{payload.rejection_reason} — {retry_note}"
            ),
            link="/today",
            is_read=False,
            is_demo=False,
            created_at=authoritative_utc,
        )
    )
    db.add(
        StudentActivity(
            student_id=submission.student_id,
            type="rejected",
            title=f"Day {submission.competition_day} submission rejected",
            detail=payload.rejection_reason[:500],
            points=0,
            is_demo=False,
            created_at=authoritative_utc,
        )
    )
    db.commit()
    db.expire_all()
    return get_admin_submission_detail(db, submission_id=submission_id)
