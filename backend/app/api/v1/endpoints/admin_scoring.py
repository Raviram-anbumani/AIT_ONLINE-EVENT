from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import (
    AdminScoringConfigCreateRequest,
    AdminScoringRecalculatePreviewData,
    AdminScoringRecalculateRequest,
    ScoringConfigItem,
)
from app.schemas.common import ApiResponse
from app.services.admin_governance_service import (
    activate_scoring_config_version,
    create_scoring_config_version,
    get_active_scoring_config_item,
    get_scoring_config_by_version,
    list_scoring_config_versions,
    recalculate_scoring_under_active_config,
)

router = APIRouter(prefix="/admin/scoring-config", tags=["Admin Scoring Configuration"])


@router.get("", response_model=ApiResponse[ScoringConfigItem])
def admin_get_active_scoring_config(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ScoringConfigItem]:
    data = get_active_scoring_config_item(db)
    return ApiResponse(
        success=True,
        message="Active scoring configuration retrieved.",
        data=data,
    )


@router.get("/versions", response_model=ApiResponse[list[ScoringConfigItem]])
def admin_list_scoring_config_versions(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[list[ScoringConfigItem]]:
    data = list_scoring_config_versions(db)
    return ApiResponse(
        success=True,
        message="Scoring configuration versions retrieved.",
        data=data,
    )


@router.post("/recalculate/preview", response_model=ApiResponse[AdminScoringRecalculatePreviewData])
def admin_preview_scoring_recalculation(
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_SCORING_CONFIG))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminScoringRecalculatePreviewData]:
    data = recalculate_scoring_under_active_config(
        db,
        admin=current_admin,
        payload=AdminScoringRecalculateRequest(confirm=False),
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Scoring recalculation impact preview computed.",
        data=data,
    )


@router.post("/recalculate", response_model=ApiResponse[AdminScoringRecalculatePreviewData])
def admin_apply_scoring_recalculation(
    payload: AdminScoringRecalculateRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_SCORING_CONFIG))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminScoringRecalculatePreviewData]:
    data = recalculate_scoring_under_active_config(
        db,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Scoring recalculation completed.",
        data=data,
    )


@router.get("/{version}", response_model=ApiResponse[ScoringConfigItem])
def admin_get_scoring_config_version(
    version: int,
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ScoringConfigItem]:
    data = get_scoring_config_by_version(db, version=version)
    return ApiResponse(
        success=True,
        message="Scoring configuration version retrieved.",
        data=data,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ScoringConfigItem],
)
def admin_create_scoring_config(
    payload: AdminScoringConfigCreateRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_SCORING_CONFIG))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[ScoringConfigItem]:
    data = create_scoring_config_version(
        db,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message=f"Scoring configuration version {data.version} created.",
        data=data,
    )


@router.post("/{version}/activate", response_model=ApiResponse[ScoringConfigItem])
def admin_activate_scoring_config(
    version: int,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.EDIT_SCORING_CONFIG))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[ScoringConfigItem]:
    data = activate_scoring_config_version(
        db,
        version=version,
        admin=current_admin,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message=f"Scoring configuration version {version} activated.",
        data=data,
    )
