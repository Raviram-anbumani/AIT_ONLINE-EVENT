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
    AdminDatabaseCleanupRequest,
    AdminDatabaseCleanupResult,
    AdminDateChangePreviewData,
    AdminDateChangePreviewRequest,
)
from app.schemas.common import ApiResponse
from app.services.admin_cleanup_service import (
    clear_all_student_data,
    clear_submissions_and_communications,
    reset_all_event_data,
)
from app.services.admin_governance_service import (
    get_admin_competition_settings,
    preview_admin_date_change,
    update_admin_competition_settings,
)

router = APIRouter(prefix="/admin/settings", tags=["Admin Competition Settings"])


@router.get("", response_model=ApiResponse[AdminCompetitionSettingsItem])
def get_competition_settings_endpoint(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminCompetitionSettingsItem]:
    data = get_admin_competition_settings(db, now_utc=now_utc)
    return ApiResponse(
        success=True,
        message="Competition settings retrieved.",
        data=data,
    )


@router.post("/preview-date-change", response_model=ApiResponse[AdminDateChangePreviewData])
def preview_competition_date_change_endpoint(
    payload: AdminDateChangePreviewRequest,
    _admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_COMPETITION_SETTINGS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AdminDateChangePreviewData]:
    data = preview_admin_date_change(db, payload=payload)
    return ApiResponse(
        success=True,
        message="Date change impact preview computed.",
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


@router.post(
    "/cleanup/submissions-and-communications",
    response_model=ApiResponse[AdminDatabaseCleanupResult],
)
def cleanup_submissions_and_communications_endpoint(
    payload: AdminDatabaseCleanupRequest,
    admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_COMPETITION_SETTINGS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminDatabaseCleanupResult]:
    data = clear_submissions_and_communications(
        db,
        admin=admin,
        confirmation_phrase=payload.confirmation_phrase,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Submissions and communications cleared safely.",
        data=data,
    )


@router.post(
    "/cleanup/all-student-data",
    response_model=ApiResponse[AdminDatabaseCleanupResult],
)
def cleanup_all_student_data_endpoint(
    payload: AdminDatabaseCleanupRequest,
    admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_COMPETITION_SETTINGS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminDatabaseCleanupResult]:
    data = clear_all_student_data(
        db,
        admin=admin,
        confirmation_phrase=payload.confirmation_phrase,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="All student data and communications cleared safely.",
        data=data,
    )


@router.post(
    "/cleanup/reset-all-event-data",
    response_model=ApiResponse[AdminDatabaseCleanupResult],
)
def cleanup_reset_all_event_data_endpoint(
    payload: AdminDatabaseCleanupRequest,
    admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_COMPETITION_SETTINGS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminDatabaseCleanupResult]:
    data = reset_all_event_data(
        db,
        admin=admin,
        confirmation_phrase=payload.confirmation_phrase,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="All event data has been reset safely for testing.",
        data=data,
    )
