from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import (
    AdminChallengeCreateRequest,
    AdminChallengeUpdateRequest,
)
from app.schemas.common import ApiResponse
from app.schemas.competition import (
    AdminChallengeItem,
    PaginatedAdminChallengesData,
)
from app.services.admin_challenge_service import (
    create_admin_challenge,
    delete_admin_challenge,
    get_admin_challenge_detail,
    update_admin_challenge,
)
from app.services.competition_service import list_admin_challenges

router = APIRouter(prefix="/admin/challenges", tags=["Admin Challenge Schedule"])


@router.get("", response_model=ApiResponse[PaginatedAdminChallengesData])
def admin_list_challenges(
    _admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
    db: Annotated[Session, Depends(get_db)],
    day_number: int | None = Query(default=None, ge=1, le=30),
    challenge_date: date | None = Query(default=None),
    difficulty: Literal["Easy", "Medium", "Hard"] | None = Query(default=None),
    schedule_status: Literal["scheduled", "draft"] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
) -> ApiResponse[PaginatedAdminChallengesData]:
    data = list_admin_challenges(
        db,
        day_number=day_number,
        challenge_date=challenge_date,
        difficulty=difficulty,
        schedule_status=schedule_status,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Challenge schedule retrieved.",
        data=data,
    )


@router.get("/{challenge_id}", response_model=ApiResponse[AdminChallengeItem])
def admin_get_challenge(
    challenge_id: str,
    _admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AdminChallengeItem]:
    data = get_admin_challenge_detail(db, challenge_id=challenge_id)
    return ApiResponse(
        success=True,
        message="Challenge details retrieved.",
        data=data,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AdminChallengeItem],
)
def admin_create_challenge(
    payload: AdminChallengeCreateRequest,
    current_admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminChallengeItem]:
    data = create_admin_challenge(
        db,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Challenge scheduled successfully.",
        data=data,
    )


@router.put("/{challenge_id}", response_model=ApiResponse[AdminChallengeItem])
@router.patch("/{challenge_id}", response_model=ApiResponse[AdminChallengeItem])
def admin_edit_challenge(
    challenge_id: str,
    payload: AdminChallengeUpdateRequest,
    current_admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminChallengeItem]:
    data = update_admin_challenge(
        db,
        challenge_id=challenge_id,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Future challenge updated successfully.",
        data=data,
    )


@router.delete("/{challenge_id}", response_model=ApiResponse[None])
def admin_remove_challenge(
    challenge_id: str,
    current_admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[None]:
    delete_admin_challenge(
        db,
        challenge_id=challenge_id,
        admin=current_admin,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Challenge removed successfully.",
        data=None,
    )
