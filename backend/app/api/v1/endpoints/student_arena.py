from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, get_current_student
from app.core.rate_limiter import enforce_auth_rate_limit
from app.db.session import get_db
from app.models.student import Student
from app.schemas.arena import (
    ArenaChallengeOverviewData,
    ArenaConsentRequest,
    ArenaDraftSaveRequest,
    ArenaEventLogRequest,
    ArenaExitRequest,
    ArenaSubmitCodeRequest,
    CodingSessionSummaryItem,
)
from app.schemas.common import ApiResponse
from app.schemas.submission import StudentSubmissionItem
from app.services.arena_service import (
    accept_rules_and_get_session,
    enter_fullscreen_arena,
    exit_arena_session,
    get_arena_challenge_overview,
    record_arena_event,
    save_session_draft,
    submit_arena_solution,
)

router = APIRouter(prefix="/student/arena", tags=["Student Coding Arena"])


@router.get(
    "/challenges/{challenge_id}",
    response_model=ApiResponse[ArenaChallengeOverviewData],
)
def get_student_arena_overview(
    challenge_id: str,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[ArenaChallengeOverviewData]:
    data = get_arena_challenge_overview(
        db,
        student=current_student,
        challenge_id=challenge_id,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Coding arena status retrieved.",
        data=data,
    )


@router.post(
    "/challenges/{challenge_id}/consent",
    response_model=ApiResponse[CodingSessionSummaryItem],
    dependencies=[Depends(enforce_auth_rate_limit("arena_session"))],
)
def consent_and_initialize_arena_session(
    challenge_id: str,
    payload: ArenaConsentRequest,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[CodingSessionSummaryItem]:
    data = accept_rules_and_get_session(
        db,
        student=current_student,
        challenge_id=challenge_id,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Assessment rules accepted and coding session initialized.",
        data=data,
    )


@router.post(
    "/sessions/{session_id}/enter-fullscreen",
    response_model=ApiResponse[CodingSessionSummaryItem],
)
def start_or_resume_fullscreen_session(
    session_id: str,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[CodingSessionSummaryItem]:
    data = enter_fullscreen_arena(
        db,
        student=current_student,
        session_id=session_id,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Fullscreen coding session active.",
        data=data,
    )


@router.put(
    "/sessions/{session_id}/draft",
    response_model=ApiResponse[CodingSessionSummaryItem],
)
def save_arena_code_draft(
    session_id: str,
    payload: ArenaDraftSaveRequest,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[CodingSessionSummaryItem]:
    data = save_session_draft(
        db,
        student=current_student,
        session_id=session_id,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Code draft saved.",
        data=data,
    )


@router.post(
    "/sessions/{session_id}/events",
    response_model=ApiResponse[CodingSessionSummaryItem],
)
def log_arena_session_event(
    session_id: str,
    payload: ArenaEventLogRequest,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[CodingSessionSummaryItem]:
    data = record_arena_event(
        db,
        student=current_student,
        session_id=session_id,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Session event recorded.",
        data=data,
    )


@router.post(
    "/sessions/{session_id}/exit",
    response_model=ApiResponse[ArenaChallengeOverviewData],
)
def exit_arena_with_attempt(
    session_id: str,
    payload: ArenaExitRequest,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[ArenaChallengeOverviewData]:
    data = exit_arena_session(
        db,
        student=current_student,
        session_id=session_id,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Coding arena exited and 1 attempt recorded.",
        data=data,
    )


@router.post(
    "/sessions/{session_id}/submit",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[StudentSubmissionItem],
    dependencies=[Depends(enforce_auth_rate_limit("arena_submit"))],
)
def submit_code_from_arena(
    session_id: str,
    payload: ArenaSubmitCodeRequest,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[StudentSubmissionItem]:
    data = submit_arena_solution(
        db,
        student=current_student,
        session_id=session_id,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Your solution has been submitted successfully for admin verification.",
        data=data,
    )
