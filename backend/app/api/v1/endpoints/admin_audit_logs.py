from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import (
    AdminAuditLogItem,
    PaginatedAdminAuditLogsData,
)
from app.schemas.common import ApiResponse
from app.services.admin_governance_service import get_audit_log_detail, list_audit_logs

router = APIRouter(prefix="/admin/audit-logs", tags=["Admin Audit Logs"])


@router.get("", response_model=ApiResponse[PaginatedAdminAuditLogsData])
def admin_list_audit_logs(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_AUDIT_LOGS))],
    db: Annotated[Session, Depends(get_db)],
    admin_id: str | None = Query(default=None),
    action: str | None = Query(default=None),
    module: str | None = Query(default=None),
    affected_record: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> ApiResponse[PaginatedAdminAuditLogsData]:
    data = list_audit_logs(
        db,
        admin_id=admin_id,
        action=action,
        module=module,
        affected_record=affected_record,
        date_from=date_from,
        date_to=date_to,
        order=order,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Audit logs retrieved.",
        data=data,
    )


@router.get("/{audit_log_id}", response_model=ApiResponse[AdminAuditLogItem])
def admin_get_audit_log(
    audit_log_id: str,
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_AUDIT_LOGS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AdminAuditLogItem]:
    data = get_audit_log_detail(db, audit_log_id=audit_log_id)
    return ApiResponse(
        success=True,
        message="Audit log record retrieved.",
        data=data,
    )
