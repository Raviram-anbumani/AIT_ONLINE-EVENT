from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import AdminDashboardData
from app.schemas.common import ApiResponse
from app.services.admin_governance_service import get_admin_dashboard_summary

router = APIRouter(prefix="/admin/dashboard", tags=["Admin Dashboard"])


@router.get("", response_model=ApiResponse[AdminDashboardData])
def admin_dashboard_summary(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminDashboardData]:
    data = get_admin_dashboard_summary(db, now_utc=now_utc)
    return ApiResponse(
        success=True,
        message="Admin dashboard summary retrieved.",
        data=data,
    )
