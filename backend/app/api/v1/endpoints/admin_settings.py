from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import (
    AdminCompetitionSettingsItem,
    AdminCompetitionSettingsUpdateRequest,
)
from app.schemas.common import ApiResponse
from app.services.admin_governance_service import (
    get_admin_competition_settings,
    update_admin_competition_settings,
)

router = APIRouter(prefix="/admin/settings", tags=["Admin Competition Settings"])


@router.get("", response_model=ApiResponse[AdminCompetitionSettingsItem])
def get_competition_settings_endpoint(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AdminCompetitionSettingsItem]:
    data = get_admin_competition_settings(db)
    return ApiResponse(
        success=True,
        message="Competition settings retrieved.",
        data=data,
    )


@router.patch("", response_model=ApiResponse[AdminCompetitionSettingsItem])
def update_competition_settings_endpoint(
    payload: AdminCompetitionSettingsUpdateRequest,
    admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_COMPETITION_SETTINGS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminCompetitionSettingsItem]:
    data = update_admin_competition_settings(
        db,
        admin=admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Competition settings updated.",
        data=data,
    )
