from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import (
    AdminAnnouncementCreateRequest,
    AdminAnnouncementItem,
    AdminAnnouncementUpdateRequest,
    PaginatedAdminAnnouncementsData,
)
from app.schemas.common import ApiResponse
from app.services.admin_announcement_service import (
    archive_admin_announcement,
    create_admin_announcement,
    delete_admin_announcement,
    get_admin_announcement_detail,
    list_admin_announcements,
    publish_admin_announcement,
    update_admin_announcement,
)

router = APIRouter(prefix="/admin/announcements", tags=["Admin Announcements"])


@router.get("", response_model=ApiResponse[PaginatedAdminAnnouncementsData])
def admin_list_announcements(
    _admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_ANNOUNCEMENTS))],
    db: Annotated[Session, Depends(get_db)],
    announcement_status: Literal["draft", "published", "archived"] | None = Query(
        default=None, alias="status"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ApiResponse[PaginatedAdminAnnouncementsData]:
    data = list_admin_announcements(
        db,
        announcement_status=announcement_status,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Announcements retrieved.",
        data=data,
    )


@router.get("/{announcement_id}", response_model=ApiResponse[AdminAnnouncementItem])
def admin_get_announcement(
    announcement_id: str,
    _admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_ANNOUNCEMENTS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AdminAnnouncementItem]:
    data = get_admin_announcement_detail(db, announcement_id=announcement_id)
    return ApiResponse(
        success=True,
        message="Announcement details retrieved.",
        data=data,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AdminAnnouncementItem],
)
def admin_create_announcement(
    payload: AdminAnnouncementCreateRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.MANAGE_ANNOUNCEMENTS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminAnnouncementItem]:
    data = create_admin_announcement(
        db,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Draft announcement created successfully.",
        data=data,
    )


@router.patch("/{announcement_id}", response_model=ApiResponse[AdminAnnouncementItem])
def admin_update_announcement(
    announcement_id: str,
    payload: AdminAnnouncementUpdateRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.MANAGE_ANNOUNCEMENTS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminAnnouncementItem]:
    data = update_admin_announcement(
        db,
        announcement_id=announcement_id,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Announcement updated successfully.",
        data=data,
    )


@router.post("/{announcement_id}/publish", response_model=ApiResponse[AdminAnnouncementItem])
def admin_publish_announcement(
    announcement_id: str,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.MANAGE_ANNOUNCEMENTS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminAnnouncementItem]:
    data = publish_admin_announcement(
        db,
        announcement_id=announcement_id,
        admin=current_admin,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Announcement published successfully.",
        data=data,
    )


@router.post("/{announcement_id}/archive", response_model=ApiResponse[AdminAnnouncementItem])
def admin_archive_announcement(
    announcement_id: str,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.MANAGE_ANNOUNCEMENTS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminAnnouncementItem]:
    data = archive_admin_announcement(
        db,
        announcement_id=announcement_id,
        admin=current_admin,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Announcement archived successfully.",
        data=data,
    )


@router.delete("/{announcement_id}", response_model=ApiResponse[None])
def admin_remove_announcement(
    announcement_id: str,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.MANAGE_ANNOUNCEMENTS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[None]:
    delete_admin_announcement(
        db,
        announcement_id=announcement_id,
        admin=current_admin,
    )
    return ApiResponse(
        success=True,
        message="Draft announcement deleted successfully.",
        data=None,
    )
