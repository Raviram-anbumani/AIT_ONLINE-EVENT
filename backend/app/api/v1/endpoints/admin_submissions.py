from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.common import ApiResponse
from app.schemas.submission import (
    AdminAcceptSubmissionRequest,
    AdminRejectSubmissionRequest,
    AdminSubmissionItem,
    PaginatedAdminSubmissionsData,
)
from app.services.submission_service import (
    accept_submission,
    get_admin_submission_detail,
    list_admin_submission_history,
    list_admin_submissions,
    reject_submission,
    undo_accept_submission,
)

router = APIRouter(prefix="/admin/submissions", tags=["Admin Submission Review"])


@router.get("", response_model=ApiResponse[PaginatedAdminSubmissionsData])
def admin_list_submissions(
    _admin: Annotated[Admin, Depends(require_permission(Permission.REVIEW_SUBMISSIONS))],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    submission_status: Literal["pending", "accepted", "rejected", "superseded"] | None = Query(
        default=None, alias="status"
    ),
    challenge_date: date | None = Query(default=None),
    challenge_id: str | None = Query(default=None),
    include_history: bool = Query(default=False),
    sort: Literal["oldest_pending", "newest", "oldest"] = Query(
        default="oldest_pending"
    ),
) -> ApiResponse[PaginatedAdminSubmissionsData]:
    data = list_admin_submissions(
        db,
        page=page,
        page_size=page_size,
        submission_status=submission_status,
        challenge_date=challenge_date,
        challenge_id=challenge_id,
        include_history=include_history,
        sort=sort,
    )
    return ApiResponse(
        success=True,
        message="Submission review queue retrieved.",
        data=data,
    )


@router.get("/{submission_id}/history", response_model=ApiResponse[list[AdminSubmissionItem]])
def admin_get_submission_history(
    submission_id: str,
    _admin: Annotated[Admin, Depends(require_permission(Permission.REVIEW_SUBMISSIONS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[list[AdminSubmissionItem]]:
    data = list_admin_submission_history(db, submission_id=submission_id)
    return ApiResponse(
        success=True,
        message="Submission version history retrieved.",
        data=data,
    )


@router.get("/{submission_id}", response_model=ApiResponse[AdminSubmissionItem])
def admin_get_submission_detail(
    submission_id: str,
    _admin: Annotated[Admin, Depends(require_permission(Permission.REVIEW_SUBMISSIONS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AdminSubmissionItem]:
    data = get_admin_submission_detail(db, submission_id=submission_id)
    return ApiResponse(
        success=True,
        message="Submission review details retrieved.",
        data=data,
    )


@router.post("/{submission_id}/accept", response_model=ApiResponse[AdminSubmissionItem])
def admin_accept_submission(
    submission_id: str,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.REVIEW_SUBMISSIONS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
    payload: AdminAcceptSubmissionRequest | None = Body(default=None),
) -> ApiResponse[AdminSubmissionItem]:
    data = accept_submission(
        db,
        submission_id=submission_id,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Submission accepted successfully.",
        data=data,
    )


@router.post(
    "/{submission_id}/undo-accept", response_model=ApiResponse[AdminSubmissionItem]
)
def admin_undo_accept_submission(
    submission_id: str,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.REVIEW_SUBMISSIONS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminSubmissionItem]:
    data = undo_accept_submission(
        db,
        submission_id=submission_id,
        admin=current_admin,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Acceptance undone — submission moved back to Pending.",
        data=data,
    )


@router.post("/{submission_id}/reject", response_model=ApiResponse[AdminSubmissionItem])
def admin_reject_submission(
    submission_id: str,
    payload: AdminRejectSubmissionRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.REVIEW_SUBMISSIONS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminSubmissionItem]:
    data = reject_submission(
        db,
        submission_id=submission_id,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Submission rejected and reason recorded.",
        data=data,
    )
