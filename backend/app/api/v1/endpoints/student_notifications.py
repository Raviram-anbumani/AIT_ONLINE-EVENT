from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_student
from app.db.session import get_db
from app.models.student import Student
from app.schemas.common import ApiResponse
from app.schemas.notifications import (
    PaginatedNotificationsData,
    PaginatedPointTransactionsData,
    StudentActivityItem,
    StudentNotificationItem,
)
from app.services.notification_service import (
    list_student_activities,
    list_student_notifications,
    list_student_point_transactions,
    mark_all_student_notifications_read,
    mark_student_achievements_seen,
    mark_student_notification_read,
)

router = APIRouter(prefix="/student", tags=["Student Notifications & Activity"])


@router.get("/notifications", response_model=ApiResponse[PaginatedNotificationsData])
def get_student_notifications(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
) -> ApiResponse[PaginatedNotificationsData]:
    data = list_student_notifications(
        db,
        student_id=current_student.id,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Notifications retrieved.",
        data=data,
    )


@router.post(
    "/notifications/{notification_id}/read",
    response_model=ApiResponse[StudentNotificationItem],
)
def read_student_notification(
    notification_id: str,
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[StudentNotificationItem]:
    item = mark_student_notification_read(
        db,
        student_id=current_student.id,
        notification_id=notification_id,
    )
    return ApiResponse(
        success=True,
        message="Notification marked as read.",
        data=item,
    )


@router.post("/notifications/read-all", response_model=ApiResponse[dict[str, int]])
def read_all_student_notifications(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[dict[str, int]]:
    updated = mark_all_student_notifications_read(db, student_id=current_student.id)
    return ApiResponse(
        success=True,
        message="All notifications marked as read.",
        data={"updated_count": updated},
    )


@router.get(
    "/point-transactions",
    response_model=ApiResponse[PaginatedPointTransactionsData],
)
def get_student_point_transactions(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> ApiResponse[PaginatedPointTransactionsData]:
    data = list_student_point_transactions(
        db,
        student_id=current_student.id,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Point transaction history retrieved.",
        data=data,
    )


@router.get("/activities", response_model=ApiResponse[list[StudentActivityItem]])
def get_student_activities(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=50),
) -> ApiResponse[list[StudentActivityItem]]:
    items = list_student_activities(
        db,
        student_id=current_student.id,
        limit=limit,
    )
    return ApiResponse(
        success=True,
        message="Student activities retrieved.",
        data=items,
    )


@router.post("/achievements/mark-seen", response_model=ApiResponse[dict[str, int]])
def mark_achievements_seen(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[dict[str, int]]:
    updated = mark_student_achievements_seen(db, student_id=current_student.id)
    return ApiResponse(
        success=True,
        message="Achievements marked as seen.",
        data={"updated_count": updated},
    )
