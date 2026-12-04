from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, get_current_student
from app.db.session import get_db
from app.models.student import Student
from app.schemas.admin_management import ScoringConfigItem
from app.schemas.auth import StudentMeData
from app.schemas.common import ApiResponse
from app.schemas.competition import (
    DailyLoginData,
    PaginatedStudentChallengesData,
    StudentAnnouncementItem,
    StudentCalendarData,
    StudentChallengeDetailData,
    StudentCompetitionInfoData,
    StudentDashboardData,
    StudentProfileUpdateRequest,
    TodayChallengeData,
)
from app.services.admin_governance_service import get_active_scoring_config_item
from app.services.competition_service import (
    get_student_calendar,
    get_student_competition_info,
    get_student_dashboard_summary,
    get_student_today_challenge,
    get_student_visible_challenge_detail,
    list_published_student_announcements,
    list_student_visible_challenges,
    update_student_own_profile,
)
from app.services.daily_login_service import record_daily_login_for_student

router = APIRouter(prefix="/student", tags=["Student Competition"])

_STATUS_NORMALIZATION = {
    "available": "Available",
    "pending": "Pending",
    "accepted": "Accepted",
    "rejected": "Rejected",
    "missed": "Missed",
}


def build_student_profile_data(student: Student) -> StudentMeData:
    """Shared profile builder reused by /auth/student/me and /student/profile."""
    return StudentMeData(student=student)  # type: ignore[arg-type]


@router.get("/dashboard", response_model=ApiResponse[StudentDashboardData])
def student_dashboard(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[StudentDashboardData]:
    data = get_student_dashboard_summary(
        db,
        student=current_student,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Student dashboard summary retrieved.",
        data=data,
    )


@router.get("/profile", response_model=ApiResponse[StudentMeData])
def student_profile(
    current_student: Annotated[Student, Depends(get_current_student)],
) -> ApiResponse[StudentMeData]:
    return ApiResponse(
        success=True,
        message="Student profile retrieved.",
        data=build_student_profile_data(current_student),
    )


@router.patch("/profile", response_model=ApiResponse[StudentMeData])
def update_student_profile(
    payload: StudentProfileUpdateRequest,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[StudentMeData]:
    updated = update_student_own_profile(
        db,
        student=current_student,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Student profile updated.",
        data=build_student_profile_data(updated),
    )


@router.get("/competition", response_model=ApiResponse[StudentCompetitionInfoData])
def student_competition_info(
    _current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[StudentCompetitionInfoData]:
    data = get_student_competition_info(db, now_utc=now_utc)
    return ApiResponse(
        success=True,
        message="Competition information retrieved.",
        data=data,
    )


@router.get("/scoring-config", response_model=ApiResponse[ScoringConfigItem])
def student_active_scoring_config(
    _current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ScoringConfigItem]:
    data = get_active_scoring_config_item(db)
    return ApiResponse(
        success=True,
        message="Active scoring configuration retrieved.",
        data=data,
    )


@router.get("/calendar", response_model=ApiResponse[StudentCalendarData])
def student_calendar(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[StudentCalendarData]:
    data = get_student_calendar(
        db,
        student=current_student,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Competition calendar retrieved.",
        data=data,
    )


@router.get("/challenges/today", response_model=ApiResponse[TodayChallengeData])
def student_today_challenge(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[TodayChallengeData]:
    data = get_student_today_challenge(
        db,
        student=current_student,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message=data.submission_message,
        data=data,
    )


@router.get("/challenges", response_model=ApiResponse[PaginatedStudentChallengesData])
def student_visible_challenges(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=366),
    difficulty: Literal["Easy", "Medium", "Hard"] | None = Query(default=None),
    day_status: str | None = Query(default=None, alias="status"),
    order: Literal["asc", "desc"] = Query(default="desc"),
) -> ApiResponse[PaginatedStudentChallengesData]:
    normalized_status: str | None = None
    if day_status is not None:
        normalized_status = _STATUS_NORMALIZATION.get(day_status.strip().lower())
        if normalized_status is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid status filter. Use Available, Pending, Accepted, Rejected, or Missed.",
            )

    data = list_student_visible_challenges(
        db,
        student=current_student,
        now_utc=now_utc,
        page=page,
        page_size=page_size,
        difficulty=difficulty,
        day_status=normalized_status,
        order=order,
    )
    return ApiResponse(
        success=True,
        message="Visible challenges retrieved.",
        data=data,
    )


@router.get("/challenges/{challenge_id}", response_model=ApiResponse[StudentChallengeDetailData])
def student_challenge_detail(
    challenge_id: str,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[StudentChallengeDetailData]:
    data = get_student_visible_challenge_detail(
        db,
        student=current_student,
        challenge_id=challenge_id,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Challenge details retrieved.",
        data=data,
    )


@router.post("/daily-login", response_model=ApiResponse[DailyLoginData])
def student_record_daily_login(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[DailyLoginData]:
    data = record_daily_login_for_student(
        db,
        student=current_student,
        now_utc=now_utc,
        commit=True,
    )
    msg = (
        "Daily login recorded successfully."
        if data.newly_recorded
        else "Daily login was already recorded for today."
    )
    return ApiResponse(success=True, message=msg, data=data)


@router.get(
    "/announcements",
    response_model=ApiResponse[list[StudentAnnouncementItem]],
)
def student_published_announcements(
    _current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[list[StudentAnnouncementItem]]:
    items = list_published_student_announcements(db)
    return ApiResponse(
        success=True,
        message="Published announcements retrieved.",
        data=items,
    )
