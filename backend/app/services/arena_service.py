from datetime import datetime
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.arena_config import (
    CODING_ASSESSMENT_RULES,
    CONSENT_STATEMENT,
    LANGUAGE_MAP,
    MAX_EXITS_PER_CHALLENGE,
    RULES_VERSION,
    build_default_starter_code_map,
    normalize_enabled_languages,
)
from app.core.time_ist import (
    compute_competition_context,
    ensure_utc,
    to_competition_tz,
)
from app.models.challenge import Challenge
from app.models.coding_session import CodingSession, CodingSessionEvent
from app.models.competition import CompetitionSettings
from app.models.notification import Notification
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.arena import (
    ArenaChallengeOverviewData,
    ArenaConsentRequest,
    ArenaDraftSaveRequest,
    ArenaEventLogRequest,
    ArenaExitRequest,
    ArenaSubmitCodeRequest,
    CodingSessionEventItem,
    CodingSessionSummaryItem,
    SupportedLanguageInfo,
)
from app.schemas.competition import StudentChallengePublic, SubmissionWindowInfo
from app.schemas.submission import StudentSubmissionItem
from app.services.competition_service import load_competition_settings_or_404
from app.services.points_service import load_active_scoring_config
from app.services.submission_service import _to_student_submission_item

OPEN_SESSION_STATUSES = ("READY", "ACTIVE", "PAUSED")


def resolve_challenge_enabled_languages(
    comp_settings: CompetitionSettings,
    challenge: Challenge | None = None,
) -> list[str]:
    if challenge is not None and challenge.supported_languages_json:
        return normalize_enabled_languages(challenge.supported_languages_json)
    return normalize_enabled_languages(comp_settings.supported_languages_json)


def _supported_language_infos(
    enabled_ids: list[str],
    challenge: Challenge,
) -> list[SupportedLanguageInfo]:
    starter_map = build_default_starter_code_map(challenge.starter_code_json)
    return [
        SupportedLanguageInfo(
            id=lang_id,
            label=LANGUAGE_MAP[lang_id]["label"],
            monaco_id=LANGUAGE_MAP[lang_id]["monaco_id"],
            extension=LANGUAGE_MAP[lang_id]["extension"],
            starter_code=starter_map[lang_id],
        )
        for lang_id in enabled_ids
        if lang_id in LANGUAGE_MAP
    ]


def _sum_session_timers(
    db: Session,
    *,
    student_id: str,
    challenge_id: str,
) -> tuple[int, int, int]:
    """Sum cumulative (active_seconds, exit_modal_seconds, total_time_seconds) across all sessions."""
    rows = db.execute(
        select(
            CodingSession.active_duration_seconds,
            CodingSession.away_duration_seconds,
        ).where(
            CodingSession.student_id == student_id,
            CodingSession.challenge_id == challenge_id,
        )
    ).all()
    active_total = sum(max(0, int(r[0] or 0)) for r in rows)
    exit_modal_total = sum(max(0, int(r[1] or 0)) for r in rows)
    return active_total, exit_modal_total, active_total + exit_modal_total


def _accumulate_session_timers(
    session: CodingSession,
    *,
    now_utc: datetime,
    is_currently_active: bool,
) -> tuple[int, int, int]:
    """Compute server-side active, exit-modal (away), and total arena seconds cleanly up to now_utc."""
    now_ts = ensure_utc(now_utc)
    active_sec = int(session.active_duration_seconds or 0)
    away_sec = int(session.away_duration_seconds or 0)

    if session.status == "ACTIVE" and session.last_active_resume_at is not None:
        resume_ts = ensure_utc(session.last_active_resume_at)
        delta = max(0, min(86400, int((now_ts - resume_ts).total_seconds())))
        active_sec += delta
        session.active_duration_seconds = active_sec
        session.last_active_resume_at = now_ts if is_currently_active else None
    elif (
        session.status == "PAUSED"
        and session.ended_at is None
        and session.last_heartbeat_at is not None
    ):
        hb_ts = ensure_utc(session.last_heartbeat_at)
        delta = max(0, min(86400, int((now_ts - hb_ts).total_seconds())))
        away_sec += delta
        session.away_duration_seconds = away_sec

    elapsed = max(0, active_sec + away_sec)
    session.total_elapsed_seconds = elapsed
    if session.ended_at is None:
        session.last_heartbeat_at = now_ts
    return active_sec, away_sec, elapsed


def _to_session_summary(
    session: CodingSession,
    *,
    tz_name: str,
    accumulated_active_all: int,
    accumulated_exit_modal_all: int = 0,
    accumulated_total_all: int | None = None,
) -> CodingSessionSummaryItem:
    resolved_total_all = (
        accumulated_total_all
        if accumulated_total_all is not None
        else accumulated_active_all + accumulated_exit_modal_all
    )
    return CodingSessionSummaryItem(
        id=session.id,
        student_id=session.student_id,
        challenge_id=session.challenge_id,
        competition_day=session.competition_day,
        session_number=session.session_number,
        status=session.status,  # type: ignore[arg-type]
        rules_version=session.rules_version,
        rules_accepted=bool(session.rules_accepted),
        rules_accepted_at=(
            ensure_utc(session.rules_accepted_at) if session.rules_accepted_at else None
        ),
        started_at=ensure_utc(session.started_at) if session.started_at else None,
        ended_at=ensure_utc(session.ended_at) if session.ended_at else None,
        active_duration_seconds=int(session.active_duration_seconds or 0),
        away_duration_seconds=int(session.away_duration_seconds or 0),
        total_elapsed_seconds=int(session.active_duration_seconds or 0)
        + int(session.away_duration_seconds or 0),
        accumulated_active_seconds_all_sessions=accumulated_active_all,
        accumulated_exit_modal_seconds_all_sessions=accumulated_exit_modal_all,
        accumulated_total_time_seconds_all_sessions=resolved_total_all,
        fullscreen_exit_count=int(session.fullscreen_exit_count or 0),
        visibility_hidden_count=int(session.visibility_hidden_count or 0),
        blur_count=int(session.blur_count or 0),
        current_language=session.current_language,
        drafts=dict(session.drafts_json or {}),
        events=[
            CodingSessionEventItem(
                id=ev.id,
                event_type=ev.event_type,
                event_timestamp=ensure_utc(ev.event_timestamp),
                event_timestamp_ist=to_competition_tz(ev.event_timestamp, tz_name),
                elapsed_seconds_snapshot=int(ev.elapsed_seconds_snapshot or 0),
                active_seconds_snapshot=int(ev.active_seconds_snapshot or 0),
                metadata=ev.metadata_json,
            )
            for ev in (session.events or [])
        ],
    )


def _load_accessible_today_challenge(
    db: Session,
    *,
    comp_settings: CompetitionSettings,
    challenge_id: str,
    now_utc: datetime,
) -> tuple[Challenge, object]:
    ctx = compute_competition_context(comp_settings, ensure_utc(now_utc))
    challenge = db.scalar(
        select(Challenge).where(
            Challenge.id == challenge_id,
            Challenge.schedule_status == "scheduled",
            Challenge.challenge_date >= comp_settings.start_date,
            Challenge.challenge_date <= comp_settings.end_date,
        )
    )
    if challenge is None or challenge.day_number > ctx.visible_max_day:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Challenge not found or not available.",
        )
    return challenge, ctx


def _load_owned_session_for_update(
    db: Session,
    *,
    student: Student,
    session_id: str,
) -> CodingSession:
    session = db.scalar(
        select(CodingSession)
        .options(
            joinedload(CodingSession.challenge),
            joinedload(CodingSession.events),
        )
        .where(
            CodingSession.id == session_id,
            CodingSession.student_id == student.id,
        )
        .with_for_update()
    )
    if session is None:
        other_exists = db.scalar(
            select(CodingSession.id).where(CodingSession.id == session_id)
        )
        if other_exists is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this coding session.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coding session not found.",
        )
    return session


def compute_student_challenge_arena_metrics(
    db: Session,
    *,
    student_id: str,
    challenge_id: str,
    competition_day: int,
    ctx,
) -> tuple[int, int, str, int]:
    """Return (exits_used, exits_remaining, arena_status, accumulated_active_seconds)."""
    sessions = list(
        db.scalars(
            select(CodingSession)
            .where(
                CodingSession.student_id == student_id,
                CodingSession.challenge_id == challenge_id,
            )
            .order_by(CodingSession.session_number.asc())
        ).all()
    )
    subs = list(
        db.scalars(
            select(Submission)
            .where(
                Submission.student_id == student_id,
                Submission.competition_day == competition_day,
            )
            .order_by(Submission.attempt_number.desc())
        ).all()
    )
    exits_used = sum(1 for s in sessions if s.status == "EXITED_UNSUCCESSFUL")
    exits_remaining = max(0, MAX_EXITS_PER_CHALLENGE - exits_used)
    accumulated_active = sum(int(s.active_duration_seconds or 0) for s in sessions)

    accepted_sub = next((s for s in subs if s.status == "accepted"), None)
    pending_sub = next((s for s in subs if s.status == "pending"), None)
    rejected_sub = next((s for s in subs if s.status == "rejected"), None)
    open_session = next((s for s in sessions if s.status in OPEN_SESSION_STATUSES), None)

    if accepted_sub is not None:
        arena_status = "COMPLETED_ACCEPTED"
    elif exits_used >= MAX_EXITS_PER_CHALLENGE:
        arena_status = "ATTEMPTS_EXHAUSTED"
    elif ctx.status != "active" or competition_day < ctx.current_day or not ctx.is_submission_window_open:
        if pending_sub is not None:
            arena_status = "PENDING_ADMIN_VERIFICATION"
        elif rejected_sub is not None:
            arena_status = "REJECTED_RETRY_AVAILABLE" if ctx.is_submission_window_open else "WINDOW_CLOSED"
        else:
            arena_status = "WINDOW_CLOSED"
    elif pending_sub is not None:
        arena_status = "PENDING_ADMIN_VERIFICATION"
    elif rejected_sub is not None:
        arena_status = "REJECTED_RETRY_AVAILABLE"
    elif open_session is not None:
        arena_status = "IN_PROGRESS"
    elif sessions:
        arena_status = "INSTRUCTIONS_PENDING"
    else:
        arena_status = "NOT_STARTED"

    return exits_used, exits_remaining, arena_status, accumulated_active


def get_arena_challenge_overview(
    db: Session,
    *,
    student: Student,
    challenge_id: str,
    now_utc: datetime,
) -> ArenaChallengeOverviewData:
    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    challenge, ctx = _load_accessible_today_challenge(
        db, comp_settings=comp_settings, challenge_id=challenge_id, now_utc=authoritative_utc
    )

    enabled_langs = resolve_challenge_enabled_languages(comp_settings, challenge)
    starter_map = build_default_starter_code_map(challenge.starter_code_json)

    sessions = list(
        db.scalars(
            select(CodingSession)
            .options(joinedload(CodingSession.events))
            .where(
                CodingSession.student_id == student.id,
                CodingSession.challenge_id == challenge.id,
            )
            .order_by(CodingSession.session_number.asc())
        ).unique().all()
    )
    submissions = list(
        db.scalars(
            select(Submission)
            .options(joinedload(Submission.challenge))
            .where(
                Submission.student_id == student.id,
                Submission.competition_day == challenge.day_number,
            )
            .order_by(Submission.attempt_number.desc())
        ).all()
    )

    exits_used, exits_remaining, arena_status, accumulated_active = (
        compute_student_challenge_arena_metrics(
            db,
            student_id=student.id,
            challenge_id=challenge.id,
            competition_day=challenge.day_number,
            ctx=ctx,
        )
    )
    accumulated_exit_modal = sum(max(0, int(s.away_duration_seconds or 0)) for s in sessions)
    accumulated_total = accumulated_active + accumulated_exit_modal
    accumulated_elapsed = accumulated_total
    open_session = next((s for s in sessions if s.status in OPEN_SESSION_STATUSES), None)

    is_today_open = (
        ctx.status == "active"
        and challenge.day_number == ctx.current_day
        and ctx.is_submission_window_open
    )
    can_start_or_resume = True
    block_reason: str | None = None
    if arena_status == "COMPLETED_ACCEPTED":
        can_start_or_resume = False
        block_reason = "This challenge has been Accepted by the administrator and is now locked."
    elif exits_used >= MAX_EXITS_PER_CHALLENGE:
        can_start_or_resume = False
        block_reason = (
            f"All {MAX_EXITS_PER_CHALLENGE} unsuccessful coding-arena exits have been used for this daily challenge."
        )
    elif not is_today_open:
        can_start_or_resume = False
        block_reason = "The assessment window for this challenge is closed."

    active_cfg = load_active_scoring_config(db)
    window_info = None
    if ctx.window_opens_at_local and ctx.window_display_close_local and ctx.window_closes_at_exclusive_local:
        window_info = SubmissionWindowInfo(
            opens_at_ist=ctx.window_opens_at_local,
            closes_at_ist=ctx.window_display_close_local,
            closes_at_exclusive_ist=ctx.window_closes_at_exclusive_local,
            remaining_seconds=ctx.remaining_seconds,
            is_open=ctx.is_submission_window_open,
            policy="Daily assessment window: 12:00:00 AM – 11:59:59 PM IST.",
        )

    challenge_public = StudentChallengePublic(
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

    return ArenaChallengeOverviewData(
        challenge=challenge_public,
        competition_status=ctx.status,  # type: ignore[arg-type]
        window=window_info,
        arena_status=arena_status,  # type: ignore[arg-type]
        max_exits=MAX_EXITS_PER_CHALLENGE,
        exits_used=exits_used,
        exits_remaining=exits_remaining,
        accumulated_active_seconds=accumulated_active,
        accumulated_exit_modal_seconds=accumulated_exit_modal,
        accumulated_total_time_seconds=accumulated_total,
        accumulated_elapsed_seconds=accumulated_elapsed,
        rules_version=RULES_VERSION,
        consent_statement=CONSENT_STATEMENT,
        assessment_rules=list(CODING_ASSESSMENT_RULES),
        supported_languages=_supported_language_infos(enabled_langs, challenge),
        active_session=(
            _to_session_summary(
                open_session,
                tz_name=ctx.timezone_name,
                accumulated_active_all=accumulated_active,
                accumulated_exit_modal_all=accumulated_exit_modal,
                accumulated_total_all=accumulated_total,
            )
            if open_session is not None
            else None
        ),
        session_history=[
            _to_session_summary(
                s,
                tz_name=ctx.timezone_name,
                accumulated_active_all=accumulated_active,
                accumulated_exit_modal_all=accumulated_exit_modal,
                accumulated_total_all=accumulated_total,
            )
            for s in sessions
        ],
        submissions=[
            _to_student_submission_item(
                sub,
                challenge=challenge,
                tz_name=ctx.timezone_name,
                comp_settings=comp_settings,
                scoring_config=active_cfg,
            )
            for sub in submissions
        ],
        can_start_or_resume=can_start_or_resume,
        block_reason=block_reason,
    )


def accept_rules_and_get_session(
    db: Session,
    *,
    student: Student,
    challenge_id: str,
    payload: ArenaConsentRequest,
    now_utc: datetime,
) -> CodingSessionSummaryItem:
    if student.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your student account has been suspended.",
        )

    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    challenge, ctx = _load_accessible_today_challenge(
        db, comp_settings=comp_settings, challenge_id=challenge_id, now_utc=authoritative_utc
    )

    if ctx.status != "active" or challenge.day_number != ctx.current_day or not ctx.is_submission_window_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Coding arena is only open for today's challenge within the active submission window.",
        )

    accepted_exists = db.scalar(
        select(Submission.id).where(
            Submission.student_id == student.id,
            Submission.competition_day == challenge.day_number,
            Submission.status == "accepted",
        )
    )
    if accepted_exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Challenge already completed and accepted. No additional sessions are permitted.",
        )

    existing_sessions = list(
        db.scalars(
            select(CodingSession)
            .options(joinedload(CodingSession.events))
            .where(
                CodingSession.student_id == student.id,
                CodingSession.challenge_id == challenge.id,
            )
            .order_by(CodingSession.session_number.asc())
            .with_for_update()
        ).unique().all()
    )

    enabled_langs = resolve_challenge_enabled_languages(comp_settings, challenge)
    chosen_lang = (
        payload.preferred_language
        if payload.preferred_language in enabled_langs
        else enabled_langs[0]
    )

    exits_used = sum(1 for s in existing_sessions if s.status == "EXITED_UNSUCCESSFUL")
    open_session = next(
        (s for s in existing_sessions if s.status in OPEN_SESSION_STATUSES),
        None,
    )

    if open_session is not None:
        open_session.rules_accepted = True
        open_session.rules_version = payload.rules_version or RULES_VERSION
        if open_session.rules_accepted_at is None:
            open_session.rules_accepted_at = authoritative_utc
        if open_session.current_language not in enabled_langs:
            open_session.current_language = chosen_lang
        db.add(
            CodingSessionEvent(
                session_id=open_session.id,
                student_id=student.id,
                challenge_id=challenge.id,
                event_type="RULES_ACCEPTED",
                event_timestamp=authoritative_utc,
                elapsed_seconds_snapshot=int(open_session.total_elapsed_seconds or 0),
                active_seconds_snapshot=int(open_session.active_duration_seconds or 0),
                metadata_json={"rules_version": open_session.rules_version, "resumed": True},
            )
        )
        db.commit()
        db.refresh(open_session)
        accumulated = sum(int(s.active_duration_seconds or 0) for s in existing_sessions)
        accumulated_exit = sum(int(s.away_duration_seconds or 0) for s in existing_sessions)
        return _to_session_summary(
            open_session,
            tz_name=ctx.timezone_name,
            accumulated_active_all=accumulated,
            accumulated_exit_modal_all=accumulated_exit,
            accumulated_total_all=accumulated + accumulated_exit,
        )

    if exits_used >= MAX_EXITS_PER_CHALLENGE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"All {MAX_EXITS_PER_CHALLENGE} unsuccessful exits have been used for this challenge. Attempts exhausted.",
        )

    # Carry forward student drafts from the most recent session so multi-language work persists across exits
    starter_map = build_default_starter_code_map(challenge.starter_code_json)
    initial_drafts = {lang: starter_map[lang] for lang in enabled_langs if lang in starter_map}
    if existing_sessions:
        latest_prev = existing_sessions[-1]
        for lang, code in (latest_prev.drafts_json or {}).items():
            if lang in enabled_langs and isinstance(code, str) and code:
                initial_drafts[lang] = code
        if payload.preferred_language is None and latest_prev.current_language in enabled_langs:
            chosen_lang = latest_prev.current_language

    session_number = exits_used + 1
    new_session = CodingSession(
        student_id=student.id,
        challenge_id=challenge.id,
        competition_day=challenge.day_number,
        session_number=session_number,
        exit_slot=None,
        status="READY",
        rules_version=payload.rules_version or RULES_VERSION,
        rules_accepted=True,
        rules_accepted_at=authoritative_utc,
        current_language=chosen_lang,
        drafts_json=initial_drafts,
    )
    db.add(new_session)
    db.flush()

    db.add(
        CodingSessionEvent(
            session_id=new_session.id,
            student_id=student.id,
            challenge_id=challenge.id,
            event_type="RULES_ACCEPTED",
            event_timestamp=authoritative_utc,
            elapsed_seconds_snapshot=0,
            active_seconds_snapshot=0,
            metadata_json={
                "rules_version": new_session.rules_version,
                "session_number": session_number,
            },
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Concurrent coding session creation conflict. Please refresh.",
        ) from exc

    db.refresh(new_session)
    accumulated = sum(int(s.active_duration_seconds or 0) for s in existing_sessions)
    accumulated_exit = sum(int(s.away_duration_seconds or 0) for s in existing_sessions)
    return _to_session_summary(
        new_session,
        tz_name=ctx.timezone_name,
        accumulated_active_all=accumulated,
        accumulated_exit_modal_all=accumulated_exit,
        accumulated_total_all=accumulated + accumulated_exit,
    )


def enter_fullscreen_arena(
    db: Session,
    *,
    student: Student,
    session_id: str,
    now_utc: datetime,
) -> CodingSessionSummaryItem:
    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    ctx = compute_competition_context(comp_settings, authoritative_utc)
    session = _load_owned_session_for_update(db, student=student, session_id=session_id)

    if session.status in ("EXITED_UNSUCCESSFUL", "COMPLETED_ACCEPTED", "ATTEMPTS_EXHAUSTED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot enter fullscreen: session is {session.status}.",
        )
    if not session.rules_accepted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment instructions must be accepted before entering fullscreen.",
        )

    accepted_exists = db.scalar(
        select(Submission.id).where(
            Submission.student_id == student.id,
            Submission.competition_day == session.competition_day,
            Submission.status == "accepted",
        )
    )
    if accepted_exists is not None:
        session.status = "COMPLETED_ACCEPTED"
        session.last_active_resume_at = None
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Challenge already completed and accepted. Arena session is locked.",
        )

    if (
        ctx.status != "active"
        or session.competition_day != ctx.current_day
        or not ctx.is_submission_window_open
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot resume coding arena outside the active competition submission window.",
        )

    is_first_start = session.started_at is None
    if is_first_start:
        session.started_at = authoritative_utc
    _accumulate_session_timers(
        session, now_utc=authoritative_utc, is_currently_active=True
    )
    session.status = "ACTIVE"
    session.ended_at = None
    session.last_active_resume_at = authoritative_utc
    session.last_heartbeat_at = authoritative_utc

    event_name = "ARENA_ENTERED" if is_first_start else "TIMER_RESUMED"
    db.add(
        CodingSessionEvent(
            session_id=session.id,
            student_id=student.id,
            challenge_id=session.challenge_id,
            event_type="FULLSCREEN_GRANTED",
            event_timestamp=authoritative_utc,
            elapsed_seconds_snapshot=session.total_elapsed_seconds,
            active_seconds_snapshot=session.active_duration_seconds,
        )
    )
    db.add(
        CodingSessionEvent(
            session_id=session.id,
            student_id=student.id,
            challenge_id=session.challenge_id,
            event_type=event_name,
            event_timestamp=authoritative_utc,
            elapsed_seconds_snapshot=session.total_elapsed_seconds,
            active_seconds_snapshot=session.active_duration_seconds,
        )
    )
    db.commit()
    db.refresh(session)

    all_active, all_exit, all_total = _sum_session_timers(
        db, student_id=student.id, challenge_id=session.challenge_id
    )
    return _to_session_summary(
        session,
        tz_name=ctx.timezone_name,
        accumulated_active_all=all_active,
        accumulated_exit_modal_all=all_exit,
        accumulated_total_all=all_total,
    )


def save_session_draft(
    db: Session,
    *,
    student: Student,
    session_id: str,
    payload: ArenaDraftSaveRequest,
    now_utc: datetime,
) -> CodingSessionSummaryItem:
    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    ctx = compute_competition_context(comp_settings, authoritative_utc)
    session = _load_owned_session_for_update(db, student=student, session_id=session_id)

    if session.status not in OPEN_SESSION_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Drafts cannot be updated after session status is {session.status}.",
        )

    accepted_exists = db.scalar(
        select(Submission.id).where(
            Submission.student_id == student.id,
            Submission.competition_day == session.competition_day,
            Submission.status == "accepted",
        )
    )
    if accepted_exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Challenge already completed and accepted. Drafts are locked.",
        )

    enabled_langs = resolve_challenge_enabled_languages(comp_settings, session.challenge)
    if payload.language not in enabled_langs:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Language '{payload.language}' is not enabled for this challenge.",
        )

    updated_drafts = dict(session.drafts_json or {})
    updated_drafts[payload.language] = payload.source_code
    session.drafts_json = updated_drafts
    if payload.active_language:
        session.current_language = payload.language
    session.updated_at = authoritative_utc
    db.commit()
    db.refresh(session)

    all_active, all_exit, all_total = _sum_session_timers(
        db, student_id=student.id, challenge_id=session.challenge_id
    )
    return _to_session_summary(
        session,
        tz_name=ctx.timezone_name,
        accumulated_active_all=all_active,
        accumulated_exit_modal_all=all_exit,
        accumulated_total_all=all_total,
    )


def record_arena_event(
    db: Session,
    *,
    student: Student,
    session_id: str,
    payload: ArenaEventLogRequest,
    now_utc: datetime,
) -> CodingSessionSummaryItem:
    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    ctx = compute_competition_context(comp_settings, authoritative_utc)
    session = _load_owned_session_for_update(db, student=student, session_id=session_id)

    if session.status not in OPEN_SESSION_STATUSES:
        all_active = sum(
            int(x or 0)
            for x in db.scalars(
                select(CodingSession.active_duration_seconds).where(
                    CodingSession.student_id == student.id,
                    CodingSession.challenge_id == session.challenge_id,
                )
            ).all()
        )
        return _to_session_summary(
            session, tz_name=ctx.timezone_name, accumulated_active_all=all_active
        )

    ev = payload.event_type
    pause_events = (
        "FULLSCREEN_EXIT",
        "TAB_HIDDEN",
        "WINDOW_BLUR",
        "NAVIGATION_ATTEMPT",
        "TIMER_PAUSED",
    )
    explicit_resume_events = ("FULLSCREEN_GRANTED", "TIMER_RESUMED")

    if ev in pause_events:
        should_stay_active = False
    elif ev in explicit_resume_events:
        should_stay_active = payload.is_fullscreen and payload.is_visible
    elif ev in ("TAB_VISIBLE", "WINDOW_FOCUS"):
        # Focus/visibility return NEVER auto-resumes a paused session; student must explicitly resume in fullscreen
        should_stay_active = (
            session.status == "ACTIVE" and payload.is_fullscreen and payload.is_visible
        )
    else:
        should_stay_active = (
            session.status == "ACTIVE" and payload.is_fullscreen and payload.is_visible
        )

    _accumulate_session_timers(
        session, now_utc=authoritative_utc, is_currently_active=should_stay_active
    )

    if ev == "FULLSCREEN_EXIT":
        session.fullscreen_exit_count = int(session.fullscreen_exit_count or 0) + 1
        session.status = "PAUSED"
        session.last_active_resume_at = None
    elif ev == "TAB_HIDDEN":
        session.visibility_hidden_count = int(session.visibility_hidden_count or 0) + 1
        session.status = "PAUSED"
        session.last_active_resume_at = None
    elif ev == "WINDOW_BLUR":
        session.blur_count = int(session.blur_count or 0) + 1
        session.status = "PAUSED"
        session.last_active_resume_at = None
    elif ev in ("NAVIGATION_ATTEMPT", "TIMER_PAUSED"):
        session.status = "PAUSED"
        session.last_active_resume_at = None
    elif ev in explicit_resume_events:
        if payload.is_fullscreen and payload.is_visible:
            session.status = "ACTIVE"
            if session.last_active_resume_at is None:
                session.last_active_resume_at = authoritative_utc
    elif ev in ("TAB_VISIBLE", "WINDOW_FOCUS"):
        # Enforce pause if returning without fullscreen even if session hadn't paused yet
        if not (payload.is_fullscreen and payload.is_visible):
            session.status = "PAUSED"
            session.last_active_resume_at = None
    elif ev == "HEARTBEAT":
        if not (payload.is_fullscreen and payload.is_visible) and session.status == "ACTIVE":
            session.status = "PAUSED"
            session.last_active_resume_at = None

    if ev != "HEARTBEAT":
        db.add(
            CodingSessionEvent(
                session_id=session.id,
                student_id=student.id,
                challenge_id=session.challenge_id,
                event_type=ev,
                event_timestamp=authoritative_utc,
                elapsed_seconds_snapshot=session.total_elapsed_seconds,
                active_seconds_snapshot=session.active_duration_seconds,
                metadata_json=payload.metadata,
            )
        )

    db.commit()
    db.refresh(session)
    all_active, all_exit, all_total = _sum_session_timers(
        db, student_id=student.id, challenge_id=session.challenge_id
    )
    return _to_session_summary(
        session,
        tz_name=ctx.timezone_name,
        accumulated_active_all=all_active,
        accumulated_exit_modal_all=all_exit,
        accumulated_total_all=all_total,
    )


def exit_arena_session(
    db: Session,
    *,
    student: Student,
    session_id: str,
    payload: ArenaExitRequest,
    now_utc: datetime,
) -> ArenaChallengeOverviewData:
    """
    Atomically mark a coding session EXITED_UNSUCCESSFUL and increment the challenge's
    exit count by exactly ONE via `exit_slot` + conditional CAS update.
    """
    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    session = _load_owned_session_for_update(db, student=student, session_id=session_id)

    # Idempotency: duplicate exit requests for an already exited session NEVER consume another attempt
    if session.status == "EXITED_UNSUCCESSFUL":
        return get_arena_challenge_overview(
            db,
            student=student,
            challenge_id=session.challenge_id,
            now_utc=authoritative_utc,
        )

    if session.status not in OPEN_SESSION_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Session cannot be exited from status '{session.status}'.",
        )

    accepted_exists = db.scalar(
        select(Submission.id).where(
            Submission.student_id == student.id,
            Submission.competition_day == session.competition_day,
            Submission.status == "accepted",
        )
    )
    if accepted_exists is not None:
        session.status = "COMPLETED_ACCEPTED"
        session.last_active_resume_at = None
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This challenge has already been Accepted; exit attempt not consumed.",
        )

    if payload.language and payload.source_code is not None:
        enabled_langs = resolve_challenge_enabled_languages(comp_settings, session.challenge)
        if payload.language in enabled_langs:
            drafts = dict(session.drafts_json or {})
            drafts[payload.language] = payload.source_code
            session.drafts_json = drafts
            session.current_language = payload.language

    _accumulate_session_timers(
        session, now_utc=authoritative_utc, is_currently_active=False
    )

    cas = db.execute(
        update(CodingSession)
        .where(
            CodingSession.id == session.id,
            CodingSession.status.in_(OPEN_SESSION_STATUSES),
            CodingSession.exit_slot.is_(None),
        )
        .values(
            status="EXITED_UNSUCCESSFUL",
            exit_slot=session.session_number,
            ended_at=authoritative_utc,
            last_active_resume_at=None,
            last_heartbeat_at=None,
            active_duration_seconds=session.active_duration_seconds,
            away_duration_seconds=session.away_duration_seconds,
            total_elapsed_seconds=session.total_elapsed_seconds,
            current_language=session.current_language,
            drafts_json=session.drafts_json,
            updated_at=authoritative_utc,
        )
    )
    if cas.rowcount != 1:
        db.rollback()
        return get_arena_challenge_overview(
            db,
            student=student,
            challenge_id=session.challenge_id,
            now_utc=authoritative_utc,
        )

    db.add(
        CodingSessionEvent(
            session_id=session.id,
            student_id=student.id,
            challenge_id=session.challenge_id,
            event_type="EXIT_CONFIRMED",
            event_timestamp=authoritative_utc,
            elapsed_seconds_snapshot=session.total_elapsed_seconds,
            active_seconds_snapshot=session.active_duration_seconds,
            metadata_json={
                "reason": payload.reason or "explicit_exit",
                **(
                    {"idempotency_key": payload.idempotency_key}
                    if payload.idempotency_key
                    else {}
                ),
            },
        )
    )

    exits_used = int(
        db.scalar(
            select(func.count(CodingSession.id)).where(
                CodingSession.student_id == student.id,
                CodingSession.challenge_id == session.challenge_id,
                CodingSession.status == "EXITED_UNSUCCESSFUL",
            )
        )
        or 0
    )
    exits_remaining = max(0, MAX_EXITS_PER_CHALLENGE - exits_used)

    if exits_used >= MAX_EXITS_PER_CHALLENGE:
        db.add(
            CodingSessionEvent(
                session_id=session.id,
                student_id=student.id,
                challenge_id=session.challenge_id,
                event_type="ATTEMPTS_EXHAUSTED",
                event_timestamp=authoritative_utc,
                elapsed_seconds_snapshot=session.total_elapsed_seconds,
                active_seconds_snapshot=session.active_duration_seconds,
            )
        )
        db.add(
            Notification(
                student_id=student.id,
                type="attempt_limit",
                title=f"Day {session.competition_day} assessment attempts exhausted.",
                message=(
                    f"You have used all {MAX_EXITS_PER_CHALLENGE} unsuccessful coding-arena exits "
                    f"for {session.challenge.title}. Previously submitted code remains in review history."
                ),
                link="/today",
                is_read=False,
                is_demo=False,
                created_at=authoritative_utc,
            )
        )
    else:
        db.add(
            Notification(
                student_id=student.id,
                type="arena_exit",
                title=f"Exited Day {session.competition_day} arena ({exits_used}/{MAX_EXITS_PER_CHALLENGE} exits used).",
                message=(
                    f"1 exit attempt consumed for {session.challenge.title}. "
                    f"{exits_remaining} exit attempt(s) remaining."
                ),
                link="/today",
                is_read=False,
                is_demo=False,
                created_at=authoritative_utc,
            )
        )

    db.commit()
    db.expire_all()
    return get_arena_challenge_overview(
        db,
        student=student,
        challenge_id=session.challenge_id,
        now_utc=authoritative_utc,
    )


def submit_arena_solution(
    db: Session,
    *,
    student: Student,
    session_id: str,
    payload: ArenaSubmitCodeRequest,
    now_utc: datetime,
) -> StudentSubmissionItem:
    """
    Create an immutable PENDING_REVIEW submission from inside an active/paused arena session.
    Does NOT consume an exit attempt; allows multiple submitted versions while remaining inside the arena.
    """
    if student.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your student account has been suspended.",
        )

    comp_settings = load_competition_settings_or_404(db)
    authoritative_utc = ensure_utc(now_utc)
    ctx = compute_competition_context(comp_settings, authoritative_utc)

    if payload.idempotency_key:
        scoped_idem = f"arena:{student.id}:{payload.idempotency_key}"
        dup = db.scalar(
            select(Submission)
            .options(joinedload(Submission.challenge))
            .where(Submission.idempotency_key == scoped_idem)
        )
        if dup is not None:
            return _to_student_submission_item(
                dup,
                challenge=dup.challenge,
                tz_name=ctx.timezone_name,
                comp_settings=comp_settings,
                scoring_config=load_active_scoring_config(db),
            )
    else:
        scoped_idem = f"arena:{student.id}:{uuid.uuid4()}"

    session = _load_owned_session_for_update(db, student=student, session_id=session_id)
    if session.status not in OPEN_SESSION_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit code because session status is '{session.status}'.",
        )

    challenge = session.challenge
    if (
        ctx.status != "active"
        or challenge.schedule_status != "scheduled"
        or challenge.day_number != ctx.current_day
        or not ctx.is_submission_window_open
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Submission window is not open for this challenge.",
        )

    enabled_langs = resolve_challenge_enabled_languages(comp_settings, challenge)
    if payload.language not in enabled_langs:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Language '{payload.language}' is not enabled for this challenge.",
        )

    # Flush timer snapshot & pause/close session cleanly so no timers tick while awaiting admin review
    _accumulate_session_timers(
        session,
        now_utc=authoritative_utc,
        is_currently_active=False,
    )
    session.status = "PAUSED"
    session.ended_at = authoritative_utc
    session.last_active_resume_at = None
    session.last_heartbeat_at = None
    updated_drafts = dict(session.drafts_json or {})
    updated_drafts[payload.language] = payload.source_code
    session.drafts_json = updated_drafts
    session.current_language = payload.language
    session.updated_at = authoritative_utc
    db.flush()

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

    if any(s.status == "accepted" for s in existing_attempts):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your challenge solution has already been accepted.",
        )

    all_sessions = list(
        db.scalars(
            select(CodingSession).where(
                CodingSession.student_id == student.id,
                CodingSession.challenge_id == challenge.id,
            )
        ).all()
    )
    exits_used = sum(1 for s in all_sessions if s.status == "EXITED_UNSUCCESSFUL")
    total_active_seconds = sum(max(0, int(s.active_duration_seconds or 0)) for s in all_sessions)
    total_exit_modal_seconds = sum(max(0, int(s.away_duration_seconds or 0)) for s in all_sessions)
    total_arena_seconds = total_active_seconds + total_exit_modal_seconds
    next_version = max((s.attempt_number for s in existing_attempts), default=0) + 1

    submission = Submission(
        student_id=student.id,
        challenge_id=challenge.id,
        competition_day=challenge.day_number,
        submission_mode="coding_arena",
        coding_session_id=session.id,
        programming_language=payload.language,
        source_code=payload.source_code,
        leetcode_username=student.leetcode_username or student.reg_no,
        submission_url=None,
        leetcode_submission_id=None,
        idempotency_key=scoped_idem,
        status="pending",
        is_latest=True,
        superseded_by_id=None,
        accepted_day_lock=None,
        submitted_at=authoritative_utc,
        within_window=True,
        window_override_approved=False,
        attempt_number=next_version,
        active_solving_seconds=total_active_seconds,
        exit_modal_seconds=total_exit_modal_seconds,
        total_time_seconds=total_arena_seconds,
        elapsed_seconds_at_submit=int(session.total_elapsed_seconds or 0),
        exit_count_at_submit=exits_used,
        awarded_difficulty_points=0,
        awarded_time_bonus=0,
        scoring_config_version=None,
        is_demo=False,
    )
    db.add(submission)
    db.flush()

    replaced_pending_ids: list[str] = []
    for prev in existing_attempts:
        prev.is_latest = False
        if prev.status == "pending":
            prev.status = "superseded"
            prev.superseded_by_id = submission.id
            prev.rejection_reason = (
                f"Superseded by newer submission v{next_version}."
            )
            prev.updated_at = authoritative_utc
            replaced_pending_ids.append(prev.id)

    db.add(
        CodingSessionEvent(
            session_id=session.id,
            student_id=student.id,
            challenge_id=challenge.id,
            event_type="SUBMISSION_CREATED",
            event_timestamp=authoritative_utc,
            elapsed_seconds_snapshot=session.total_elapsed_seconds,
            active_seconds_snapshot=session.active_duration_seconds,
            metadata_json={
                "submission_id": submission.id,
                "version": next_version,
                "language": payload.language,
                **(
                    {"replaced_pending_ids": replaced_pending_ids}
                    if replaced_pending_ids
                    else {}
                ),
            },
        )
    )
    replace_note = (
        " Your previous pending version has been replaced in the active review queue and preserved in history."
        if replaced_pending_ids
        else ""
    )
    db.add(
        Notification(
            student_id=student.id,
            type="submitted",
            title=f"Day {challenge.day_number} solution (v{next_version}) submitted.",
            message=(
                f"Your {LANGUAGE_MAP[payload.language]['label']} solution for {challenge.title} "
                f"is now the latest submission awaiting admin verification.{replace_note} No exit attempt was consumed."
            ),
            link="/today",
            is_read=False,
            is_demo=False,
            created_at=authoritative_utc,
        )
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if payload.idempotency_key:
            dup_after = db.scalar(
                select(Submission)
                .options(joinedload(Submission.challenge))
                .where(Submission.idempotency_key == scoped_idem)
            )
            if dup_after is not None:
                return _to_student_submission_item(
                    dup_after,
                    challenge=dup_after.challenge,
                    tz_name=ctx.timezone_name,
                    comp_settings=comp_settings,
                    scoring_config=load_active_scoring_config(db),
                )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate submission detected. Please check your submitted versions.",
        ) from exc

    db.refresh(submission)
    return _to_student_submission_item(
        submission,
        challenge=challenge,
        tz_name=ctx.timezone_name,
        comp_settings=comp_settings,
        scoring_config=load_active_scoring_config(db),
    )
