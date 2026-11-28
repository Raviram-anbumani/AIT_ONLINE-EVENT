from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import (
    AdminPointAdjustmentCreateRequest,
    AdminPointAdjustmentItem,
    PaginatedAdminPointAdjustmentsData,
)
from app.schemas.common import ApiResponse
from app.services.admin_governance_service import (
    create_point_adjustment,
    get_point_adjustment_detail,
    list_point_adjustments,
)

router = APIRouter(prefix="/admin/point-adjustments", tags=["Admin Point Adjustments"])


@router.get("", response_model=ApiResponse[PaginatedAdminPointAdjustmentsData])
def admin_list_point_adjustments(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_STUDENTS))],
    db: Annotated[Session, Depends(get_db)],
    student_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ApiResponse[PaginatedAdminPointAdjustmentsData]:
    data = list_point_adjustments(
        db,
        student_id=student_id,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Point adjustments retrieved.",
        data=data,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AdminPointAdjustmentItem],
)
def admin_create_point_adjustment(
    payload: AdminPointAdjustmentCreateRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.PERFORM_POINT_ADJUSTMENTS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminPointAdjustmentItem]:
    data = create_point_adjustment(
        db,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Point adjustment recorded successfully.",
        data=data,
    )


@router.get("/{adjustment_id}", response_model=ApiResponse[AdminPointAdjustmentItem])
def admin_get_point_adjustment_detail(
    adjustment_id: str,
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_STUDENTS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AdminPointAdjustmentItem]:
    data = get_point_adjustment_detail(db, adjustment_id=adjustment_id)
    return ApiResponse(
        success=True,
        message="Point adjustment details retrieved.",
        data=data,
    )
