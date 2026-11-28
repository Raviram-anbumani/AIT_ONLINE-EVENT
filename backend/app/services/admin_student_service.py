from datetime import datetime
import math

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import AdminRole
from app.core.time_ist import compute_competition_context, ensure_utc, to_competition_tz
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.auth_session import AuthSession
from app.models.daily_login import DailyLogin
from app.models.point_transaction import PointTransaction
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.admin_management import (
    AdminStudentDetailData,
    AdminStudentListItem,
    AdminStudentPointBreakdown,
    AdminStudentSubmissionSummary,
    AdminStudentUpdateRequest,
    PaginatedAdminStudentsData,
)
from app.schemas.competition import EarnedAchievementItem
from app.schemas.submission import StudentSubmissionItem
from app.services.achievement_service import get_student_achievements_summary
from app.services.competition_service import load_competition_settings_or_404
from app.services.points_service import get_student_point_breakdown
from app.services.streak_service import compute_accepted_streak_metrics


def _role_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def _compute_streaks_map(
    db: Session,
    *,
    student_ids: list[str],
    now_utc: datetime,
) -> tuple[dict[str, set[int]], int, int, str, bool]:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)
    if not student_ids:
        return {}, ctx.current_day, ctx.total_days, ctx.status, ctx.is_submission_window_open

    rows = db.execute(
        select(Submission.student_id, Submission.competition_day).where(
            Submission.student_id.in_(student_ids),
            Submission.status == "accepted",
        )
    ).all()
    by_student: dict[str, set[int]] = {}
    for stu_id, day_num in rows:
        by_student.setdefault(stu_id, set()).add(day_num)
    return (
        by_student,
        ctx.current_day,
        ctx.total_days,
        ctx.status,
        ctx.is_submission_window_open,
    )


def list_admin_students(
    db: Session,
    *,
    now_utc: datetime,
    search: str | None = None,
    department: str | None = None,
    year: str | None = None,
    account_status: str | None = None,
    sort: str = "created_at",
    order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedAdminStudentsData:
    points_subq = (
        select(
            PointTransaction.student_id.label("stu_id"),
            func.coalesce(func.sum(PointTransaction.points), 0).label("total_points"),
        )
        .group_by(PointTransaction.student_id)
        .subquery()
    )
    accepted_subq = (
        select(
            Submission.student_id.label("stu_id"),
            func.count(func.distinct(Submission.competition_day)).label("accepted_count"),
        )
        .where(Submission.status == "accepted")
        .group_by(Submission.student_id)
        .subquery()
    )

    total_pts_col = func.coalesce(points_subq.c.total_points, 0)
    accepted_col = func.coalesce(accepted_subq.c.accepted_count, 0)

    stmt = (
        select(Student, total_pts_col, accepted_col)
        .outerjoin(points_subq, Student.id == points_subq.c.stu_id)
        .outerjoin(accepted_subq, Student.id == accepted_subq.c.stu_id)
    )
    count_stmt = select(func.count(Student.id))

    conditions = []
    if search and search.strip():
        pattern = f"%{search.strip().lower()}%"
        conditions.append(
            or_(
                func.lower(Student.name).like(pattern),
                func.lower(Student.email).like(pattern),
                func.lower(Student.reg_no).like(pattern),
                func.lower(Student.leetcode_username).like(pattern),
            )
        )
    if department:
        conditions.append(Student.department == department)
    if year:
        conditions.append(Student.year == year)
    if account_status:
        conditions.append(Student.account_status == account_status)

    for cond in conditions:
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    sort_col_map = {
        "name": func.lower(Student.name),
        "reg_no": Student.reg_no,
        "points": total_pts_col,
        "accepted": accepted_col,
        "created_at": Student.created_at,
    }
    sort_col = sort_col_map.get(sort, Student.created_at)
    order_expr = sort_col.asc() if order == "asc" else sort_col.desc()

    rows = db.execute(
        stmt.order_by(order_expr, Student.id.asc()).offset(offset).limit(page_size)
    ).all()

    student_ids = [stu.id for stu, _, _ in rows]
    accepted_map, cur_day, total_days, comp_status, win_open = _compute_streaks_map(
        db,
        student_ids=student_ids,
        now_utc=now_utc,
    )

    items: list[AdminStudentListItem] = []
    for stu, pts, acc_cnt in rows:
        metrics = compute_accepted_streak_metrics(
            accepted_map.get(stu.id, set()),
            current_day=cur_day,
            total_days=total_days,
            competition_status=comp_status,
            is_window_open=win_open,
        )
        items.append(
            AdminStudentListItem(
                id=stu.id,
                name=stu.name,
                email=stu.email,
                reg_no=stu.reg_no,
                college=stu.college,
                department=stu.department,
                year=stu.year,
                leetcode_username=stu.leetcode_username,
                account_status=stu.account_status,  # type: ignore[arg-type]
                created_at=ensure_utc(stu.created_at),
                last_login_at=(
                    ensure_utc(stu.last_login_at) if stu.last_login_at else None
                ),
                accepted_challenges_count=int(acc_cnt or 0),
                total_points=int(pts or 0),
                current_streak=metrics.current_streak,
            )
        )

    return PaginatedAdminStudentsData(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_admin_student_detail(
    db: Session,
    *,
    student_id: str,
    now_utc: datetime,
    submissions_page: int = 1,
    submissions_page_size: int = 20,
) -> AdminStudentDetailData:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    breakdown = get_student_point_breakdown(db, student_id=student.id)

    sub_counts_rows = db.execute(
        select(Submission.status, func.count(Submission.id))
        .where(Submission.student_id == student.id)
        .group_by(Submission.status)
    ).all()
    sub_counts = {str(st): int(cnt or 0) for st, cnt in sub_counts_rows}

    accepted_days = set(
        db.scalars(
            select(Submission.competition_day).where(
                Submission.student_id == student.id,
                Submission.status == "accepted",
            )
        ).all()
    )
    streak_metrics = compute_accepted_streak_metrics(
        accepted_days,
        current_day=ctx.current_day,
        total_days=ctx.total_days,
        competition_status=ctx.status,
        is_window_open=ctx.is_submission_window_open,
    )

    daily_login_count = int(
        db.scalar(
            select(func.count(DailyLogin.id)).where(
                DailyLogin.student_id == student.id
            )
        )
        or 0
    )

    submissions_total = sum(sub_counts.values())
    offset = (submissions_page - 1) * submissions_page_size
    sub_rows = list(
        db.scalars(
            select(Submission)
            .options(joinedload(Submission.challenge))
            .where(Submission.student_id == student.id)
            .order_by(Submission.submitted_at.desc(), Submission.attempt_number.desc())
            .offset(offset)
            .limit(submissions_page_size)
        ).all()
    )

    sub_items = [
        StudentSubmissionItem(
            id=sub.id,
            challenge_id=sub.challenge_id,
            challenge_title=sub.challenge.title,
            difficulty=sub.challenge.difficulty,
            competition_day=sub.competition_day,
            competition_date=sub.challenge.challenge_date,
            submission_url=sub.submission_url,
            leetcode_submission_id=sub.leetcode_submission_id,
            attempt_number=sub.attempt_number,
            status=sub.status,  # type: ignore[arg-type]
            submitted_at=ensure_utc(sub.submitted_at),
            submitted_at_ist=to_competition_tz(sub.submitted_at, tz_name),
            within_window=sub.within_window,
            reviewed_at=ensure_utc(sub.reviewed_at) if sub.reviewed_at else None,
            reviewed_at_ist=(
                to_competition_tz(sub.reviewed_at, tz_name) if sub.reviewed_at else None
            ),
            rejection_reason=sub.rejection_reason if sub.status == "rejected" else None,
            awarded_difficulty_points=sub.awarded_difficulty_points,
            awarded_time_bonus=sub.awarded_time_bonus,
            scoring_config_version=sub.scoring_config_version,
        )
        for sub in sub_rows
    ]

    achievements = [
        EarnedAchievementItem(**badge)
        for badge in get_student_achievements_summary(db, student_id=student.id)
    ]

    return AdminStudentDetailData(
        student=AdminStudentListItem(
            id=student.id,
            name=student.name,
            email=student.email,
            reg_no=student.reg_no,
            college=student.college,
            department=student.department,
            year=student.year,
            leetcode_username=student.leetcode_username,
            account_status=student.account_status,  # type: ignore[arg-type]
            created_at=ensure_utc(student.created_at),
            last_login_at=(
                ensure_utc(student.last_login_at) if student.last_login_at else None
            ),
            accepted_challenges_count=len(accepted_days),
            total_points=breakdown.total_points,
            current_streak=streak_metrics.current_streak,
        ),
        submission_summary=AdminStudentSubmissionSummary(
            total_submissions=submissions_total,
            accepted_count=sub_counts.get("accepted", 0),
            pending_count=sub_counts.get("pending", 0),
            rejected_count=sub_counts.get("rejected", 0),
        ),
        point_breakdown=AdminStudentPointBreakdown(
            total_points=breakdown.total_points,
            difficulty_points=breakdown.difficulty_points,
            time_bonus_points=breakdown.time_bonus_points,
            daily_login_points=breakdown.daily_login_points,
            streak_bonus_points=breakdown.streak_bonus_points,
            completion_bonus_points=breakdown.completion_bonus_points,
            adjustment_points=breakdown.adjustment_points,
        ),
        longest_streak=streak_metrics.longest_streak,
        daily_login_count=daily_login_count,
        achievements=achievements,
        submissions_total=submissions_total,
        submissions_page=submissions_page,
        submissions_page_size=submissions_page_size,
        submissions=sub_items,
    )


def update_admin_student_profile(
    db: Session,
    *,
    student_id: str,
    admin: Admin,
    payload: AdminStudentUpdateRequest,
    now_utc: datetime,
) -> AdminStudentListItem:
    student = db.scalar(
        select(Student).where(Student.id == student_id).with_for_update()
    )
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    changes: list[str] = []
    if payload.name is not None and payload.name != student.name:
        changes.append(f"name: '{student.name}' -> '{payload.name}'")
        student.name = payload.name
    if payload.department is not None and payload.department != student.department:
        changes.append(f"department: '{student.department}' -> '{payload.department}'")
        student.department = payload.department
    if payload.year is not None and payload.year != student.year:
        changes.append(f"year: '{student.year}' -> '{payload.year}'")
        student.year = payload.year
    if payload.college is not None and payload.college != student.college:
        changes.append(f"college: '{student.college}' -> '{payload.college}'")
        student.college = payload.college
    if (
        payload.leetcode_username is not None
        and payload.leetcode_username != student.leetcode_username
    ):
        changes.append(
            f"leetcode_username: '{student.leetcode_username}' -> '{payload.leetcode_username}'"
        )
        student.leetcode_username = payload.leetcode_username

    if changes:
        student.updated_at = ensure_utc(now_utc)
        db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=_role_label(admin.role),
                action="STUDENT_PROFILE_UPDATED",
                module="Students",
                affected_record=f"{student.name} ({student.reg_no})",
                description=f"{admin.name} updated profile fields: {'; '.join(changes)}.",
            )
        )
        db.commit()
        db.refresh(student)

    detail = get_admin_student_detail(
        db,
        student_id=student.id,
        now_utc=now_utc,
        submissions_page=1,
        submissions_page_size=1,
    )
    return detail.student


def suspend_student_account(
    db: Session,
    *,
    student_id: str,
    admin: Admin,
    reason: str,
    now_utc: datetime,
) -> AdminStudentListItem:
    authoritative_utc = ensure_utc(now_utc)
    student = db.scalar(
        select(Student).where(Student.id == student_id).with_for_update()
    )
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    if student.account_status == "suspended":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student account is already suspended.",
        )

    student.account_status = "suspended"
    student.updated_at = authoritative_utc

    db.execute(
        update(AuthSession)
        .where(
            AuthSession.student_id == student.id,
            AuthSession.revoked_at.is_(None),
        )
        .values(
            revoked_at=authoritative_utc,
            revoked_reason="account_suspended",
        )
    )

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="STUDENT_SUSPENDED",
            module="Students",
            affected_record=f"{student.name} ({student.reg_no})",
            description=f"{admin.name} suspended {student.reg_no} and revoked active sessions.",
            reason=reason,
        )
    )
    db.commit()

    detail = get_admin_student_detail(
        db,
        student_id=student.id,
        now_utc=authoritative_utc,
        submissions_page=1,
        submissions_page_size=1,
    )
    return detail.student


def reactivate_student_account(
    db: Session,
    *,
    student_id: str,
    admin: Admin,
    reason: str,
    now_utc: datetime,
) -> AdminStudentListItem:
    authoritative_utc = ensure_utc(now_utc)
    student = db.scalar(
        select(Student).where(Student.id == student_id).with_for_update()
    )
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    if student.account_status == "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student account is already active.",
        )

    student.account_status = "active"
    student.updated_at = authoritative_utc

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="STUDENT_REACTIVATED",
            module="Students",
            affected_record=f"{student.name} ({student.reg_no})",
            description=f"{admin.name} reactivated student account {student.reg_no}.",
            reason=reason,
        )
    )
    db.commit()

    detail = get_admin_student_detail(
        db,
        student_id=student.id,
        now_utc=authoritative_utc,
        submissions_page=1,
        submissions_page_size=1,
    )
    return detail.student
