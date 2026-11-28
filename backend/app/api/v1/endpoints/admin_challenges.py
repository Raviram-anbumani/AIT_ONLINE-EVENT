from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, require_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin_management import (
    AdminChallengeCreateRequest,
    AdminChallengeUpdateRequest,
    AdminExcelImportCommitResult,
    AdminExcelImportPreviewData,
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
from app.services.admin_excel_service import (
    build_problems_excel_template,
    commit_excel_bulk_upload,
    preview_excel_bulk_upload,
)
from app.services.competition_service import list_admin_challenges

router = APIRouter(prefix="/admin/challenges", tags=["Admin Challenge Schedule"])


@router.get("", response_model=ApiResponse[PaginatedAdminChallengesData])
def admin_list_challenges(
    _admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
    db: Annotated[Session, Depends(get_db)],
    day_number: int | None = Query(default=None, ge=1, le=366),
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


@router.get("/excel-template")
def admin_download_excel_template(
    _admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
) -> Response:
    xlsx_bytes = build_problems_excel_template()
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="decade_dash_problems_template.xlsx"'
        },
    )


@router.post(
    "/bulk-upload/preview",
    response_model=ApiResponse[AdminExcelImportPreviewData],
)
async def admin_preview_excel_bulk_upload(
    current_admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
    file: UploadFile = File(...),
) -> ApiResponse[AdminExcelImportPreviewData]:
    _ = current_admin
    file_bytes = await file.read()
    data = preview_excel_bulk_upload(
        db,
        filename=file.filename or "upload.xlsx",
        file_bytes=file_bytes,
        now_utc=now_utc,
    )
    return ApiResponse(
        success=True,
        message="Excel import preview generated.",
        data=data,
    )


@router.post(
    "/bulk-upload/commit",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AdminExcelImportCommitResult],
)
async def admin_commit_excel_bulk_upload(
    current_admin: Annotated[Admin, Depends(require_permission(Permission.MANAGE_PROBLEMS))],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
    file: UploadFile = File(...),
    conflict_mode: Literal["cancel", "skip_conflicts", "replace_future"] = Form(default="cancel"),
    skip_invalid_rows: bool = Form(default=False),
) -> ApiResponse[AdminExcelImportCommitResult]:
    file_bytes = await file.read()
    data = commit_excel_bulk_upload(
        db,
        admin=current_admin,
        filename=file.filename or "upload.xlsx",
        file_bytes=file_bytes,
        now_utc=now_utc,
        conflict_mode=conflict_mode,
        skip_invalid_rows=skip_invalid_rows,
    )
    return ApiResponse(
        success=True,
        message=data.summary_message,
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
