from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.common import ApiResponse
from app.schemas.leaderboard import AdminFreezeLeaderboardRequest, PaginatedLeaderboardData
from app.services.leaderboard_service import (
    freeze_leaderboard_and_close_competition,
    get_paginated_leaderboard,
)

router = APIRouter(prefix="/admin/leaderboard", tags=["Admin Leaderboard"])


@router.get("", response_model=ApiResponse[PaginatedLeaderboardData])
def admin_leaderboard(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_LEADERBOARD))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    department: str | None = Query(default=None),
    year: str | None = Query(default=None),
    account_status: Literal["active", "suspended"] | None = Query(default=None),
    search: str | None = Query(default=None),
) -> ApiResponse[PaginatedLeaderboardData]:
    data = get_paginated_leaderboard(
        db,
        now_utc=now_utc,
        current_student_id=None,
        include_suspended=True,
        account_status=account_status,
        department=department,
        year=year,
        search=search,
        page=page,
        page_size=page_size,
        include_pending_count=True,
    )
    return ApiResponse(
        success=True,
        message="Admin leaderboard retrieved.",
        data=data,
    )


@router.post("/freeze", response_model=ApiResponse[PaginatedLeaderboardData])
def admin_freeze_leaderboard(
    payload: AdminFreezeLeaderboardRequest,
    admin: Annotated[Admin, Depends(require_permission(Permission.FREEZE_LEADERBOARD))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[PaginatedLeaderboardData]:
    data = freeze_leaderboard_and_close_competition(
        db,
        admin=admin,
        now_utc=now_utc,
        confirm_with_pending=payload.confirm_with_pending,
        reason=payload.reason,
    )
    return ApiResponse(
        success=True,
        message="Final leaderboard frozen and competition closed.",
        data=data,
    )
