from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import (
    AdminStudentDetailData,
    AdminStudentListItem,
    AdminStudentStatusChangeRequest,
    AdminStudentUpdateRequest,
    PaginatedAdminStudentsData,
)
from app.schemas.common import ApiResponse
from app.services.admin_student_service import (
    get_admin_student_detail,
    list_admin_students,
    reactivate_student_account,
    suspend_student_account,
    update_admin_student_profile,
)

router = APIRouter(prefix="/admin/students", tags=["Admin Student Management"])


@router.get("", response_model=ApiResponse[PaginatedAdminStudentsData])
def admin_list_students(
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_STUDENTS))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
    search: str | None = Query(default=None, max_length=120),
    department: str | None = Query(default=None, max_length=120),
    year: str | None = Query(default=None, max_length=40),
    account_status: Literal["active", "suspended"] | None = Query(default=None),
    sort: Literal["name", "reg_no", "points", "accepted", "created_at"] = Query(
        default="created_at"
    ),
    order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ApiResponse[PaginatedAdminStudentsData]:
    data = list_admin_students(
        db,
        now_utc=now_utc,
        search=search,
        department=department,
        year=year,
        account_status=account_status,
        sort=sort,
        order=order,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Students retrieved.",
        data=data,
    )


@router.get("/{student_id}", response_model=ApiResponse[AdminStudentDetailData])
def admin_get_student_detail(
    student_id: str,
    _admin: Annotated[Admin, Depends(require_permission(Permission.VIEW_STUDENTS))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
    submissions_page: int = Query(default=1, ge=1),
    submissions_page_size: int = Query(default=20, ge=1, le=50),
) -> ApiResponse[AdminStudentDetailData]:
    data = get_admin_student_detail(
        db,
        student_id=student_id,
        now_utc=now_utc,
        submissions_page=submissions_page,
        submissions_page_size=submissions_page_size,
    )
    return ApiResponse(
        success=True,
        message="Student details retrieved.",
        data=data,
    )


@router.patch("/{student_id}", response_model=ApiResponse[AdminStudentListItem])
def admin_patch_student_profile(
    student_id: str,
    payload: AdminStudentUpdateRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.MANAGE_STUDENT_STATUS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminStudentListItem]:
    data = update_admin_student_profile(
        db,
        student_id=student_id,
        admin=current_admin,
        payload=payload,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Student profile updated successfully.",
        data=data,
    )


@router.post("/{student_id}/suspend", response_model=ApiResponse[AdminStudentListItem])
def admin_suspend_student(
    student_id: str,
    payload: AdminStudentStatusChangeRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.MANAGE_STUDENT_STATUS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminStudentListItem]:
    data = suspend_student_account(
        db,
        student_id=student_id,
        admin=current_admin,
        reason=payload.reason,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Student account suspended and active sessions revoked.",
        data=data,
    )


@router.post("/{student_id}/reactivate", response_model=ApiResponse[AdminStudentListItem])
def admin_reactivate_student(
    student_id: str,
    payload: AdminStudentStatusChangeRequest,
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.MANAGE_STUDENT_STATUS))
    ],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
) -> ApiResponse[AdminStudentListItem]:
    data = reactivate_student_account(
        db,
        student_id=student_id,
        admin=current_admin,
        reason=payload.reason,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Student account reactivated successfully.",
        data=data,
    )
