from datetime import datetime
import math

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.rbac import AdminRole
from app.core.time_ist import CompetitionContext, compute_competition_context, ensure_utc
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.competition import CompetitionSettings
from app.models.leaderboard_snapshot import LeaderboardSnapshot
from app.models.point_transaction import PointTransaction
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.leaderboard import LeaderboardEntryItem, PaginatedLeaderboardData
from app.services.competition_service import load_competition_settings_or_404
from app.services.streak_service import compute_accepted_streak_metrics

TIE_BREAKING_POLICY = (
    "1. Higher total points; 2. Higher accepted challenges count; "
    "3. Higher cumulative time bonus; 4. Higher longest streak; "
    "5. Earlier first accepted submission timestamp; 6. Name ascending."
)


def compute_ranked_leaderboard_entries(
    db: Session,
    *,
    comp_settings: CompetitionSettings,
    ctx: CompetitionContext,
    current_student_id: str | None = None,
    include_suspended: bool = False,
) -> list[LeaderboardEntryItem]:
    """
    Compute the deterministic, ledger-backed leaderboard across students.
    All point totals and time bonuses are derived strictly from `point_transactions`.
    """
    student_stmt = select(Student)
    if not include_suspended:
        student_stmt = student_stmt.where(Student.account_status == "active")
    students = list(db.scalars(student_stmt).all())
    if not students:
        return []

    student_ids = [s.id for s in students]

    # Aggregate point transactions by (student_id, transaction_type) in a single query
    pt_rows = db.execute(
        select(
            PointTransaction.student_id,
            PointTransaction.transaction_type,
            func.coalesce(func.sum(PointTransaction.points), 0),
        )
        .where(PointTransaction.student_id.in_(student_ids))
        .group_by(PointTransaction.student_id, PointTransaction.transaction_type)
    ).all()

    points_by_student: dict[str, dict[str, int]] = {}
    for stu_id, tx_type, pts in pt_rows:
        bucket = points_by_student.setdefault(stu_id, {})
        bucket[tx_type] = int(pts or 0)

    # Fetch accepted submissions for solved count, earliest accepted submission time, and streak days
    accepted_rows = db.execute(
        select(
            Submission.student_id,
            Submission.competition_day,
            Submission.submitted_at,
        ).where(
            Submission.student_id.in_(student_ids),
            Submission.status == "accepted",
        )
    ).all()

    days_by_student: dict[str, set[int]] = {}
    earliest_by_student: dict[str, datetime] = {}
    for stu_id, comp_day, sub_at in accepted_rows:
        days_by_student.setdefault(stu_id, set()).add(int(comp_day))
        sub_utc = ensure_utc(sub_at)
        prev_earliest = earliest_by_student.get(stu_id)
        if prev_earliest is None or sub_utc < prev_earliest:
            earliest_by_student[stu_id] = sub_utc

    entries: list[LeaderboardEntryItem] = []
    for stu in students:
        pts_map = points_by_student.get(stu.id, {})
        diff_pts = pts_map.get("challenge_difficulty", 0)
        time_pts = pts_map.get("time_bonus", 0)
        login_pts = pts_map.get("daily_login", 0)
        streak_pts = pts_map.get("streak_bonus", 0)
        completion_pts = pts_map.get("completion_bonus", 0)
        adj_pts = (
            pts_map.get("manual_adjustment", 0)
            + pts_map.get("correction", 0)
            + pts_map.get("reversal", 0)
        )
        total_pts = diff_pts + time_pts + login_pts + streak_pts + completion_pts + adj_pts

        accepted_days = days_by_student.get(stu.id, set())
        streak_metrics = compute_accepted_streak_metrics(
            accepted_days,
            current_day=ctx.current_day,
            total_days=ctx.total_days,
            competition_status=ctx.status,
            is_window_open=ctx.is_submission_window_open,
        )
        earliest_ts = earliest_by_student.get(stu.id)

        entries.append(
            LeaderboardEntryItem(
                rank=1,
                student_id=stu.id,
                name=stu.name,
                reg_no=stu.reg_no,
                college=stu.college,
                department=stu.department,
                year=stu.year,
                leetcode_username=stu.leetcode_username,
                avatar_color=stu.avatar_color,
                account_status=stu.account_status,  # type: ignore[arg-type]
                total_points=total_pts,
                difficulty_points=diff_pts,
                time_bonus_points=time_pts,
                daily_login_points=login_pts,
                streak_bonus_points=streak_pts,
                completion_bonus_points=completion_pts,
                adjustment_points=adj_pts,
                solved_count=len(accepted_days),
                current_streak=streak_metrics.current_streak,
                longest_streak=streak_metrics.longest_streak,
                earliest_accepted_at=earliest_ts,
                is_current_user=(stu.id == current_student_id),
            )
        )

    entries.sort(
        key=lambda e: (
            -e.total_points,
            -e.solved_count,
            -e.time_bonus_points,
            -e.longest_streak,
            e.earliest_accepted_at.timestamp() if e.earliest_accepted_at else float("inf"),
            e.name.lower(),
            e.student_id,
        )
    )

    ranked: list[LeaderboardEntryItem] = []
    for idx, entry in enumerate(entries, start=1):
        ranked.append(entry.model_copy(update={"rank": idx}))
    return ranked


def get_paginated_leaderboard(
    db: Session,
    *,
    now_utc: datetime,
    current_student_id: str | None = None,
    include_suspended: bool = False,
    account_status: str | None = None,
    department: str | None = None,
    year: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
    include_pending_count: bool = False,
) -> PaginatedLeaderboardData:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)

    ranked = compute_ranked_leaderboard_entries(
        db,
        comp_settings=comp_settings,
        ctx=ctx,
        current_student_id=current_student_id,
        include_suspended=include_suspended,
    )

    current_user_entry = next((e for e in ranked if e.is_current_user), None)

    filtered = ranked
    if account_status:
        filtered = [e for e in filtered if e.account_status == account_status]
    if department:
        dept_l = department.strip().lower()
        filtered = [e for e in filtered if e.department.lower() == dept_l]
    if year:
        year_l = year.strip().lower()
        filtered = [e for e in filtered if e.year.lower() == year_l]
    if search and search.strip():
        q = search.strip().lower()
        filtered = [
            e
            for e in filtered
            if q in e.name.lower()
            or q in e.reg_no.lower()
            or q in e.department.lower()
            or (e.leetcode_username and q in e.leetcode_username.lower())
        ]

    total = len(filtered)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size
    page_items = filtered[offset : offset + page_size]

    pending_count: int | None = None
    if include_pending_count:
        pending_count = int(
            db.scalar(
                select(func.count(Submission.id)).where(Submission.status == "pending")
            )
            or 0
        )

    return PaginatedLeaderboardData(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        leaderboard_frozen=bool(comp_settings.leaderboard_frozen),
        tie_breaking_policy=TIE_BREAKING_POLICY,
        current_user_entry=current_user_entry,
        pending_submissions_count=pending_count,
    )


def freeze_leaderboard_and_close_competition(
    db: Session,
    *,
    admin: Admin,
    now_utc: datetime,
    confirm_with_pending: bool = False,
    reason: str | None = None,
) -> PaginatedLeaderboardData:
    authoritative_utc = ensure_utc(now_utc)
    comp_settings = load_competition_settings_or_404(db)
    if comp_settings.leaderboard_frozen:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Leaderboard is already frozen.",
        )

    pending_count = int(
        db.scalar(select(func.count(Submission.id)).where(Submission.status == "pending"))
        or 0
    )
    if pending_count > 0 and not confirm_with_pending:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{pending_count} pending submission(s) remain in the review queue. "
                "Set confirm_with_pending=true to freeze anyway."
            ),
        )

    ctx = compute_competition_context(comp_settings, authoritative_utc)
    ranked = compute_ranked_leaderboard_entries(
        db,
        comp_settings=comp_settings,
        ctx=ctx,
        include_suspended=False,
    )
    snap_day = max(1, min(ctx.total_days, ctx.current_day if ctx.current_day > 0 else ctx.total_days))

    # Replace any prior final snapshot for snap_day idempotently
    existing_snaps = list(
        db.scalars(
            select(LeaderboardSnapshot).where(
                LeaderboardSnapshot.competition_day == snap_day,
                LeaderboardSnapshot.is_final.is_(True),
            )
        ).all()
    )
    for row in existing_snaps:
        db.delete(row)
    db.flush()

    for entry in ranked:
        db.add(
            LeaderboardSnapshot(
                competition_day=snap_day,
                student_id=entry.student_id,
                rank_position=entry.rank,
                total_points=entry.total_points,
                solved_count=entry.solved_count,
                time_bonus_points=entry.time_bonus_points,
                longest_streak=entry.longest_streak,
                earliest_accepted_at=entry.earliest_accepted_at,
                is_final=True,
                is_demo=False,
                snapshot_created_at=authoritative_utc,
            )
        )

    comp_settings.leaderboard_frozen = True
    comp_settings.event_status = "completed"
    comp_settings.updated_at = authoritative_utc

    role_label = "Super Admin" if admin.role == AdminRole.SUPER_ADMIN.value else "Club Admin"
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=role_label,
            action="LEADERBOARD_FROZEN",
            module="Leaderboard",
            affected_record=f"{comp_settings.competition_name} (Day {snap_day})",
            description=(
                f"{admin.name} froze final leaderboard with {len(ranked)} ranked students "
                f"and closed the competition."
            ),
            reason=reason,
        )
    )
    db.commit()

    return get_paginated_leaderboard(
        db,
        now_utc=authoritative_utc,
        include_suspended=True,
        include_pending_count=True,
    )
