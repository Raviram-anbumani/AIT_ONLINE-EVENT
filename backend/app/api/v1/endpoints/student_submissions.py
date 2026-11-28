from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, get_current_student
from app.db.session import get_db
from app.models.student import Student
from app.schemas.common import ApiResponse
from app.schemas.submission import (
    PaginatedStudentSubmissionsData,
    StudentSubmissionItem,
    StudentSubmitRequest,
)
from app.services.submission_service import (
    get_student_submission_detail,
    list_student_submissions,
    submit_daily_challenge,
)

router = APIRouter(prefix="/student/submissions", tags=["Student Submissions"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[StudentSubmissionItem],
)
def create_student_submission(
    payload: StudentSubmitRequest,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[StudentSubmissionItem]:
    item = submit_daily_challenge(
        db,
        student=current_student,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Submission received and queued for coding club verification.",
        data=item,
    )


@router.get("", response_model=ApiResponse[PaginatedStudentSubmissionsData])
def list_my_submissions(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    submission_status: Literal["pending", "accepted", "rejected"] | None = Query(
        default=None, alias="status"
    ),
    challenge_date: date | None = Query(default=None),
    order: Literal["asc", "desc"] = Query(default="desc"),
) -> ApiResponse[PaginatedStudentSubmissionsData]:
    data = list_student_submissions(
        db,
        student=current_student,
        page=page,
        page_size=page_size,
        submission_status=submission_status,
        challenge_date=challenge_date,
        order=order,
    )
    return ApiResponse(
        success=True,
        message="Student submissions retrieved.",
        data=data,
    )


@router.get("/{submission_id}", response_model=ApiResponse[StudentSubmissionItem])
def get_my_submission_detail(
    submission_id: str,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[StudentSubmissionItem]:
    item = get_student_submission_detail(
        db,
        student=current_student,
        submission_id=submission_id,
    )
    return ApiResponse(
        success=True,
        message="Submission details retrieved.",
        data=item,
    )
