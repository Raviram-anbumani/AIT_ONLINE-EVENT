from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now, get_current_student
from app.db.session import get_db
from app.models.student import Student
from app.schemas.common import ApiResponse
from app.schemas.leaderboard import PaginatedLeaderboardData
from app.services.leaderboard_service import get_paginated_leaderboard

router = APIRouter(prefix="/student/leaderboard", tags=["Student Leaderboard"])


@router.get("", response_model=ApiResponse[PaginatedLeaderboardData])
def student_leaderboard(
    current_student: Annotated[Student, Depends(get_current_student)],
    db: Annotated[Session, Depends(get_db)],
    now_utc: Annotated[datetime, Depends(get_authoritative_now)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    department: str | None = Query(default=None),
    year: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> ApiResponse[PaginatedLeaderboardData]:
    data = get_paginated_leaderboard(
        db,
        now_utc=now_utc,
        current_student_id=current_student.id,
        include_suspended=False,
        department=department,
        year=year,
        search=search,
        page=page,
        page_size=page_size,
        include_pending_count=False,
    )
    return ApiResponse(
        success=True,
        message="Leaderboard retrieved.",
        data=data,
    )
