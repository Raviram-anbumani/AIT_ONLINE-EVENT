from datetime import date, datetime, time, timedelta
import math
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.arena_config import normalize_enabled_languages
from app.core.config import get_settings
from app.core.dev_clock import get_dev_clock_status
from app.core.rbac import AdminRole
from app.core.time_ist import (
    compute_competition_context,
    ensure_utc,
    get_authoritative_now_utc,
    get_submission_window_bounds,
)
from app.db.validators import (
    DEFAULT_CODING_TIME_BONUS_TIERS,
    validate_coding_time_bonus_tiers_config,
    validate_streak_milestones_config,
)
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.excel_import_batch import ExcelImportBatch
from app.models.point_adjustment import PointAdjustment
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.admin_management import (
    AdminAuditLogItem,
    AdminCompetitionSettingsItem,
    AdminCompetitionSettingsUpdateRequest,
    AdminDailySubmissionPoint,
    AdminDashboardData,
    AdminDateChangePreviewData,
    AdminDateChangePreviewRequest,
    AdminExcelImportBatchItem,
    AdminPointAdjustmentCreateRequest,
    AdminPointAdjustmentItem,
    AdminScoringConfigCreateRequest,
    AdminScoringRecalculatePreviewData,
    AdminScoringRecalculateRequest,
    PaginatedAdminAuditLogsData,
    PaginatedAdminPointAdjustmentsData,
    ScoringConfigItem,
)
from app.services.competition_service import load_competition_settings_or_404
from app.services.points_service import (
    create_point_transaction_idempotent,
    get_student_point_breakdown,
    load_active_scoring_config,
)
from app.services.scoring_service import (
    calculate_coding_active_time_bonus,
    get_student_challenge_active_seconds,
    resolve_difficulty_points,
)
from app.services.streak_service import compute_accepted_streak_metrics
from app.services.submission_service import _to_admin_submission_item


def _role_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def _to_scoring_config_item(cfg: ScoringConfig) -> ScoringConfigItem:
    return ScoringConfigItem(
        id=cfg.id,
        version=cfg.version,
        easy_points=cfg.easy_points,
        medium_points=cfg.medium_points,
        hard_points=cfg.hard_points,
        login_points=cfg.login_points,
        completion_bonus=cfg.completion_bonus,
        completion_bonus_enabled=cfg.completion_bonus_enabled,
        coding_time_bonus_enabled=bool(getattr(cfg, "coding_time_bonus_enabled", True)),
        coding_time_bonus_tiers=list(
            getattr(cfg, "coding_time_bonus_tiers_json", None)
            or DEFAULT_CODING_TIME_BONUS_TIERS
        ),
        streak_milestones=list(cfg.streak_milestones_json),
        time_bonus_intervals=list(cfg.time_bonus_intervals_json or []),
        is_active=cfg.is_active,
        created_at=ensure_utc(cfg.created_at),
        updated_at=ensure_utc(cfg.updated_at),
        activated_at=ensure_utc(cfg.activated_at) if cfg.activated_at else None,
        created_by_admin_id=cfg.created_by_admin_id,
        updated_by_admin_id=cfg.updated_by_admin_id,
        activated_by_admin_id=cfg.activated_by_admin_id,
    )


def _to_point_adjustment_item(adj: PointAdjustment) -> AdminPointAdjustmentItem:
    return AdminPointAdjustmentItem(
        id=adj.id,
        student_id=adj.student_id,
        student_name=adj.student.name,
        student_reg_no=adj.student.reg_no,
        admin_id=adj.admin_id,
        admin_name=adj.admin.name,
        point_transaction_id=adj.point_transaction_id,
        amount=adj.amount,
        previous_points=adj.previous_points,
        new_points=adj.new_points,
        reason=adj.reason,
        note=adj.note,
        created_at=ensure_utc(adj.created_at),
    )


def _to_audit_log_item(log: AuditLog) -> AdminAuditLogItem:
    return AdminAuditLogItem(
        id=log.id,
        admin_id=log.admin_id,
        admin_name=log.admin_name,
        admin_role=log.admin_role,
        action=log.action,
        module=log.module,
        affected_record=log.affected_record,
        description=log.description,
        reason=log.reason,
        created_at=ensure_utc(log.created_at),
    )


# ---------------------------------------------------------------------------
# Scoring Config Versioning
# ---------------------------------------------------------------------------
def get_active_scoring_config_item(db: Session) -> ScoringConfigItem:
    cfg = load_active_scoring_config(db)
    return _to_scoring_config_item(cfg)


def list_scoring_config_versions(db: Session) -> list[ScoringConfigItem]:
    rows = list(
        db.scalars(
            select(ScoringConfig).order_by(ScoringConfig.version.desc())
        ).all()
    )
    return [_to_scoring_config_item(row) for row in rows]


def get_scoring_config_by_version(db: Session, *, version: int) -> ScoringConfigItem:
    cfg = db.scalar(select(ScoringConfig).where(ScoringConfig.version == version))
    if cfg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scoring configuration version {version} not found.",
        )
    return _to_scoring_config_item(cfg)


def create_scoring_config_version(
    db: Session,
    *,
    admin: Admin,
    payload: AdminScoringConfigCreateRequest,
    now_utc: datetime,
) -> ScoringConfigItem:
    authoritative_utc = ensure_utc(now_utc)
    max_version = int(db.scalar(select(func.coalesce(func.max(ScoringConfig.version), 0))) or 0)
    next_version = max_version + 1

    raw_tiers = (
        [item.model_dump() for item in payload.coding_time_bonus_tiers]
        if payload.coding_time_bonus_tiers is not None
        else [dict(t) for t in DEFAULT_CODING_TIME_BONUS_TIERS]
    )
    tiers = validate_coding_time_bonus_tiers_config(raw_tiers)
    milestones = validate_streak_milestones_config(
        [item.model_dump() for item in payload.streak_milestones]
    )

    cfg = ScoringConfig(
        version=next_version,
        easy_points=payload.easy_points,
        medium_points=payload.medium_points,
        hard_points=payload.hard_points,
        login_points=payload.login_points,
        completion_bonus=payload.completion_bonus,
        completion_bonus_enabled=payload.completion_bonus_enabled,
        coding_time_bonus_enabled=bool(payload.coding_time_bonus_enabled),
        coding_time_bonus_tiers_json=tiers,
        streak_milestones_json=milestones,
        time_bonus_intervals_json=[],
        is_active=False,
        created_at=authoritative_utc,
        updated_at=authoritative_utc,
        created_by_admin_id=admin.id,
        updated_by_admin_id=admin.id,
        activated_by_admin_id=None,
        activated_at=None,
    )
    db.add(cfg)
    db.flush()

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="SCORING_CONFIG_CREATED",
            module="Scoring Config",
            affected_record=f"ScoringConfig v{cfg.version}",
            description=(
                f"{admin.name} created inactive scoring configuration v{cfg.version} "
                f"(Easy={cfg.easy_points}, Medium={cfg.medium_points}, Hard={cfg.hard_points}, "
                f"Login={cfg.login_points}, completion_bonus_enabled={cfg.completion_bonus_enabled})."
            ),
        )
    )
    db.commit()
    db.refresh(cfg)
    return _to_scoring_config_item(cfg)


def activate_scoring_config_version(
    db: Session,
    *,
    version: int,
    admin: Admin,
    now_utc: datetime,
) -> ScoringConfigItem:
    """
    Atomically deactivate the prior active version and activate `version`.
    Never alters or recalculates prior immutable point transactions.
    """
    authoritative_utc = ensure_utc(now_utc)
    target = db.scalar(
        select(ScoringConfig)
        .where(ScoringConfig.version == version)
        .with_for_update()
    )
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scoring configuration version {version} not found.",
        )

    if target.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Scoring configuration version {version} is already active.",
        )

    validate_coding_time_bonus_tiers_config(
        target.coding_time_bonus_tiers_json or DEFAULT_CODING_TIME_BONUS_TIERS
    )
    validate_streak_milestones_config(target.streak_milestones_json)

    try:
        db.execute(
            update(ScoringConfig)
            .where(ScoringConfig.is_active.is_(True))
            .values(
                is_active=False,
                active_slot=None,
                updated_by_admin_id=admin.id,
                updated_at=authoritative_utc,
            )
        )
        db.flush()

        cas = db.execute(
            update(ScoringConfig)
            .where(ScoringConfig.id == target.id, ScoringConfig.is_active.is_(False))
            .values(
                is_active=True,
                active_slot=1,
                activated_at=authoritative_utc,
                activated_by_admin_id=admin.id,
                updated_by_admin_id=admin.id,
                updated_at=authoritative_utc,
            )
        )
        if cas.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Scoring configuration activation conflicted concurrently.",
            )

        db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=_role_label(admin.role),
                action="SCORING_CONFIG_ACTIVATED",
                module="Scoring Config",
                affected_record=f"ScoringConfig v{target.version}",
                description=(
                    f"{admin.name} activated scoring configuration v{target.version} for future scoring events."
                ),
            )
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Concurrent scoring configuration activation conflict.",
        ) from exc

    db.expire_all()
    return get_scoring_config_by_version(db, version=version)


# ---------------------------------------------------------------------------
# Point Adjustments (Immutable Compensating Ledger Entries)
# ---------------------------------------------------------------------------
def list_point_adjustments(
    db: Session,
    *,
    student_id: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedAdminPointAdjustmentsData:
    stmt = select(PointAdjustment).options(
        joinedload(PointAdjustment.student),
        joinedload(PointAdjustment.admin),
    )
    count_stmt = select(func.count(PointAdjustment.id))

    if student_id is not None:
        stmt = stmt.where(PointAdjustment.student_id == student_id)
        count_stmt = count_stmt.where(PointAdjustment.student_id == student_id)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = list(
        db.scalars(
            stmt.order_by(PointAdjustment.created_at.desc())
            .offset(offset)
            .limit(page_size)
        ).all()
    )
    return PaginatedAdminPointAdjustmentsData(
        items=[_to_point_adjustment_item(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_point_adjustment_detail(
    db: Session, *, adjustment_id: str
) -> AdminPointAdjustmentItem:
    adj = db.scalar(
        select(PointAdjustment)
        .options(
            joinedload(PointAdjustment.student),
            joinedload(PointAdjustment.admin),
        )
        .where(PointAdjustment.id == adjustment_id)
    )
    if adj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Point adjustment not found.",
        )
    return _to_point_adjustment_item(adj)


def create_point_adjustment(
    db: Session,
    *,
    admin: Admin,
    payload: AdminPointAdjustmentCreateRequest,
    now_utc: datetime,
) -> AdminPointAdjustmentItem:
    comp_settings = load_competition_settings_or_404(db)
    if not comp_settings.allow_admin_point_adjustments:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manual point adjustments are currently disabled in Event Settings.",
        )

    authoritative_utc = ensure_utc(now_utc)
    student = db.scalar(
        select(Student).where(Student.id == payload.student_id).with_for_update()
    )
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    adj_id = str(uuid.uuid4())
    tx_id = str(uuid.uuid4())
    idem_key = (
        f"adjustment:client:{student.id}:{payload.idempotency_key.strip()}"
        if payload.idempotency_key
        else f"adjustment:{adj_id}"
    )

    if payload.idempotency_key:
        existing_tx = db.scalar(
            select(PointTransaction.id).where(
                PointTransaction.idempotency_key == idem_key
            )
        )
        if existing_tx is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate point adjustment request detected.",
            )

    breakdown = get_student_point_breakdown(db, student_id=student.id)
    previous_points = breakdown.total_points
    new_points = previous_points + payload.amount

    tx = PointTransaction(
        id=tx_id,
        student_id=student.id,
        transaction_type="manual_adjustment",
        points=payload.amount,
        description=f"Admin adjustment ({payload.amount:+d} pts): {payload.reason}",
        related_admin_id=admin.id,
        related_event_id=adj_id,
        idempotency_key=idem_key,
        is_demo=False,
        created_at=authoritative_utc,
    )
    adj = PointAdjustment(
        id=adj_id,
        student_id=student.id,
        admin_id=admin.id,
        point_transaction_id=tx_id,
        amount=payload.amount,
        previous_points=previous_points,
        new_points=new_points,
        reason=payload.reason,
        note=payload.note,
        is_demo=False,
        created_at=authoritative_utc,
    )

    try:
        db.add(tx)
        db.flush()
        db.add(adj)
        db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=_role_label(admin.role),
                action="POINT_ADJUSTMENT",
                module="Point Adjustments",
                affected_record=f"{student.name} ({student.reg_no})",
                description=(
                    f"{admin.name} adjusted {payload.amount:+d} pts for {student.reg_no} "
                    f"({previous_points} -> {new_points})."
                ),
                reason=payload.reason,
            )
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate or conflicting point adjustment.",
        ) from exc

    return get_point_adjustment_detail(db, adjustment_id=adj_id)


# ---------------------------------------------------------------------------
# Read-only Audit Logs & Admin Dashboard Aggregation
# ---------------------------------------------------------------------------
def list_audit_logs(
    db: Session,
    *,
    admin_id: str | None = None,
    action: str | None = None,
    module: str | None = None,
    affected_record: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    order: str = "desc",
    page: int = 1,
    page_size: int = 25,
) -> PaginatedAdminAuditLogsData:
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))
    conditions = []

    if admin_id:
        conditions.append(AuditLog.admin_id == admin_id)
    if action:
        conditions.append(AuditLog.action == action)
    if module:
        conditions.append(AuditLog.module == module)
    if affected_record and affected_record.strip():
        conditions.append(
            func.lower(AuditLog.affected_record).like(
                f"%{affected_record.strip().lower()}%"
            )
        )
    if date_from is not None:
        start_utc, _, _, _, _ = get_submission_window_bounds(date_from, tz_name=tz_name)
        conditions.append(AuditLog.created_at >= start_utc)
    if date_to is not None:
        _, end_excl_utc, _, _, _ = get_submission_window_bounds(date_to, tz_name=tz_name)
        conditions.append(AuditLog.created_at < end_excl_utc)

    for cond in conditions:
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    order_expr = (
        AuditLog.created_at.asc() if order == "asc" else AuditLog.created_at.desc()
    )
    rows = list(
        db.scalars(
            stmt.order_by(order_expr, AuditLog.id.asc()).offset(offset).limit(page_size)
        ).all()
    )

    return PaginatedAdminAuditLogsData(
        items=[_to_audit_log_item(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_audit_log_detail(db: Session, *, audit_log_id: str) -> AdminAuditLogItem:
    row = db.get(AuditLog, audit_log_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit log record not found.",
        )
    return _to_audit_log_item(row)


def get_admin_dashboard_summary(
    db: Session,
    *,
    now_utc: datetime,
) -> AdminDashboardData:
    comp_settings = load_competition_settings_or_404(db)
    ctx = compute_competition_context(comp_settings, now_utc)
    tz_name = comp_settings.timezone or "Asia/Kolkata"

    student_status_rows = db.execute(
        select(Student.account_status, func.count(Student.id)).group_by(
            Student.account_status
        )
    ).all()
    stu_counts = {str(st): int(cnt or 0) for st, cnt in student_status_rows}
    active_students = stu_counts.get("active", 0)
    suspended_students = stu_counts.get("suspended", 0)
    active_participants_count = int(
        db.scalar(
            select(func.count(func.distinct(Submission.student_id))).where(
                Submission.status == "accepted"
            )
        )
        or 0
    )

    scheduled_challenges = int(
        db.scalar(
            select(func.count(Challenge.id)).where(
                Challenge.schedule_status == "scheduled",
                Challenge.day_number.is_not(None),
                Challenge.day_number >= 1,
                Challenge.day_number <= ctx.total_days,
            )
        )
        or 0
    )
    draft_challenges = int(
        db.scalar(
            select(func.count(Challenge.id)).where(
                Challenge.schedule_status == "draft",
                Challenge.day_number.is_not(None),
                Challenge.day_number >= 1,
                Challenge.day_number <= ctx.total_days,
            )
        )
        or 0
    )
    assigned_challenges = scheduled_challenges + draft_challenges
    published_challenges = 0
    if ctx.visible_max_date is not None:
        published_challenges = int(
            db.scalar(
                select(func.count(Challenge.id)).where(
                    Challenge.schedule_status == "scheduled",
                    Challenge.day_number.is_not(None),
                    Challenge.day_number >= 1,
                    Challenge.day_number <= ctx.total_days,
                    Challenge.challenge_date >= comp_settings.start_date,
                    Challenge.challenge_date <= ctx.visible_max_date,
                )
            )
            or 0
        )
    upcoming_challenges = max(0, scheduled_challenges - published_challenges)

    today_challenge_assigned = False
    today_challenge_id: str | None = None
    today_challenge_title: str | None = None
    today_challenge_status = "unassigned"
    if ctx.status == "upcoming":
        today_challenge_status = "upcoming"
    elif ctx.status == "completed":
        today_challenge_status = "completed"
    elif 1 <= ctx.current_day <= ctx.total_days:
        today_row = db.scalar(
            select(Challenge).where(
                Challenge.day_number == ctx.current_day,
                Challenge.schedule_status.in_(("scheduled", "draft")),
            )
        )
        if today_row is not None:
            today_challenge_assigned = True
            today_challenge_id = today_row.id
            today_challenge_title = today_row.title
            today_challenge_status = (
                "draft" if today_row.schedule_status == "draft" else "published"
            )

    sub_status_rows = db.execute(
        select(Submission.status, func.count(Submission.id))
        .where(
            Submission.is_latest.is_(True),
            Submission.status != "superseded",
        )
        .group_by(Submission.status)
    ).all()
    sub_counts = {str(st): int(cnt or 0) for st, cnt in sub_status_rows}

    series_end = min(ctx.total_days, max(ctx.current_day, min(7, ctx.total_days)))
    series_start = max(1, series_end - 6)
    day_sub_rows = db.execute(
        select(
            Submission.competition_day,
            Submission.status,
            func.count(Submission.id),
        )
        .where(
            Submission.competition_day >= series_start,
            Submission.competition_day <= series_end,
            Submission.is_latest.is_(True),
            Submission.status != "superseded",
        )
        .group_by(Submission.competition_day, Submission.status)
    ).all()
    day_sub_map: dict[tuple[int, str], int] = {
        (int(d), str(st)): int(cnt or 0) for d, st, cnt in day_sub_rows
    }
    daily_submission_series = [
        AdminDailySubmissionPoint(
            day=d,
            accepted=day_sub_map.get((d, "accepted"), 0),
            pending=day_sub_map.get((d, "pending"), 0),
            rejected=day_sub_map.get((d, "rejected"), 0),
        )
        for d in range(series_start, series_end + 1)
    ]

    total_points_awarded = int(
        db.scalar(select(func.coalesce(func.sum(PointTransaction.points), 0))) or 0
    )

    recent_audit_rows = list(
        db.scalars(
            select(AuditLog).order_by(AuditLog.created_at.desc()).limit(10)
        ).all()
    )
    recent_sub_rows = list(
        db.scalars(
            select(Submission)
            .where(
                Submission.is_latest.is_(True),
                Submission.status != "superseded",
            )
            .options(
                joinedload(Submission.student),
                joinedload(Submission.challenge),
                joinedload(Submission.reviewed_by_admin),
            )
            .order_by(Submission.submitted_at.desc())
            .limit(10)
        ).all()
    )
    active_scoring_cfg = load_active_scoring_config(db)

    missing_challenge_slots = max(0, ctx.total_days - assigned_challenges)
    pool_challenges_count = int(
        db.scalar(
            select(func.count(Challenge.id)).where(Challenge.schedule_status == "pool")
        )
        or 0
    )
    recent_import_rows = list(
        db.scalars(
            select(ExcelImportBatch)
            .order_by(ExcelImportBatch.created_at.desc())
            .limit(8)
        ).all()
    )

    clock_info = get_dev_clock_status(get_settings())
    return AdminDashboardData(
        competition_name=ctx.competition_name,
        competition_status=ctx.status,  # type: ignore[arg-type]
        current_day=ctx.current_day,
        total_days=ctx.total_days,
        server_time_ist=ctx.now_local,
        is_time_simulated=bool(clock_info["active"]),
        total_registered_students=active_students + suspended_students,
        active_students=active_students,
        suspended_students=suspended_students,
        active_participants_count=active_participants_count,
        assigned_challenges=assigned_challenges,
        scheduled_challenges=scheduled_challenges,
        draft_challenges=draft_challenges,
        published_challenges=published_challenges,
        upcoming_challenges=upcoming_challenges,
        missing_challenge_slots=missing_challenge_slots,
        pool_challenges_count=pool_challenges_count,
        today_challenge_assigned=today_challenge_assigned,
        today_challenge_id=today_challenge_id,
        today_challenge_title=today_challenge_title,
        today_challenge_status=today_challenge_status,
        pending_submissions=sub_counts.get("pending", 0),
        accepted_submissions=sub_counts.get("accepted", 0),
        rejected_submissions=sub_counts.get("rejected", 0),
        total_problems_solved=sub_counts.get("accepted", 0),
        total_points_awarded=total_points_awarded,
        daily_submission_series=daily_submission_series,
        recent_admin_activity=[_to_audit_log_item(row) for row in recent_audit_rows],
        recent_submissions=[
            _to_admin_submission_item(
                row,
                tz_name=tz_name,
                comp_settings=comp_settings,
                scoring_config=active_scoring_cfg,
            )
            for row in recent_sub_rows
        ],
        recent_imports=[
            AdminExcelImportBatchItem(
                id=b.id,
                filename=b.filename,
                admin_name=b.admin_name,
                total_non_empty_rows=b.total_non_empty_rows,
                valid_rows_count=b.valid_rows_count,
                assigned_count=b.assigned_count,
                pooled_count=b.pooled_count,
                replaced_count=b.replaced_count,
                skipped_conflicts_count=b.skipped_conflicts_count,
                skipped_invalid_count=b.skipped_invalid_count,
                missing_slots_remaining=b.missing_slots_remaining,
                summary_message=b.summary_message,
                created_at=ensure_utc(b.created_at),
            )
            for b in recent_import_rows
        ],
    )


# ---------------------------------------------------------------------------
# Competition Settings
# ---------------------------------------------------------------------------
def _to_competition_settings_item(
    comp, now_utc: datetime | None = None
) -> AdminCompetitionSettingsItem:
    ctx = compute_competition_context(comp, ensure_utc(now_utc or get_authoritative_now_utc()))
    return AdminCompetitionSettingsItem(
        id=comp.id,
        competition_name=comp.competition_name,
        tagline=comp.tagline,
        start_date=comp.start_date,
        end_date=comp.end_date,
        conclusion_date=comp.conclusion_date,
        total_days=ctx.total_days,
        winner_announcement_period=comp.winner_announcement_period,
        timezone=comp.timezone,
        submission_window_start=comp.submission_window_start.strftime("%H:%M:%S"),
        submission_window_end=comp.submission_window_end.strftime("%H:%M:%S"),
        registration_enabled=bool(comp.registration_enabled),
        event_status=ctx.status,  # type: ignore[arg-type]
        allow_admin_point_adjustments=bool(comp.allow_admin_point_adjustments),
        leaderboard_frozen=bool(comp.leaderboard_frozen),
        supported_languages=normalize_enabled_languages(comp.supported_languages_json),
        updated_at=ensure_utc(comp.updated_at),
    )


def _parse_hhmmss(raw: str) -> time:
    parts = raw.strip().split(":")
    if len(parts) not in (2, 3):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Time must be in HH:MM or HH:MM:SS format.",
        )
    try:
        hour = int(parts[0])
        minute = int(parts[1])
        second = int(parts[2]) if len(parts) == 3 else 0
        return time(hour=hour, minute=minute, second=second)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid time value.",
        ) from exc


def get_admin_competition_settings(
    db: Session, *, now_utc: datetime | None = None
) -> AdminCompetitionSettingsItem:
    comp = load_competition_settings_or_404(db)
    return _to_competition_settings_item(comp, now_utc=now_utc)


def preview_admin_date_change(
    db: Session,
    *,
    payload: AdminDateChangePreviewRequest,
) -> AdminDateChangePreviewData:
    comp = load_competition_settings_or_404(db)
    if payload.start_date > payload.end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Start date must not be after end date.",
        )
    current_total = max(1, (comp.end_date - comp.start_date).days + 1)
    proposed_total = max(1, (payload.end_date - payload.start_date).days + 1)
    if proposed_total > 366:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Competition duration cannot exceed 366 days.",
        )

    challenges_to_shift = int(
        db.scalar(
            select(func.count(Challenge.id)).where(
                Challenge.day_number <= proposed_total
            )
        )
        or 0
    )
    out_of_range_challenges = int(
        db.scalar(
            select(func.count(Challenge.id)).where(
                Challenge.day_number > proposed_total
            )
        )
        or 0
    )
    affected_submissions_count = int(
        db.scalar(
            select(func.count(Submission.id)).where(
                Submission.competition_day > proposed_total
            )
        )
        or 0
    )
    affected_accepted_submissions_count = int(
        db.scalar(
            select(func.count(Submission.id)).where(
                Submission.competition_day > proposed_total,
                Submission.status == "accepted",
            )
        )
        or 0
    )

    warnings: list[str] = []
    if challenges_to_shift > 0 and (
        payload.start_date != comp.start_date or payload.end_date != comp.end_date
    ):
        warnings.append(
            f"{challenges_to_shift} existing challenge(s) (Days 1–{min(proposed_total, current_total)}) "
            f"will have their calendar dates aligned to {payload.start_date.isoformat()}."
        )
    if out_of_range_challenges > 0:
        warnings.append(
            f"{out_of_range_challenges} challenge(s) beyond Day {proposed_total} will be preserved as draft/out-of-range without deletion."
        )
    if affected_accepted_submissions_count > 0:
        warnings.append(
            f"{affected_accepted_submissions_count} accepted submission(s) exist beyond Day {proposed_total}; "
            "historical point ledger entries will be preserved and derived streaks recomputed."
        )

    requires_confirm = comp.event_status in ("active", "completed")
    return AdminDateChangePreviewData(
        current_start_date=comp.start_date,
        current_end_date=comp.end_date,
        current_total_days=current_total,
        proposed_start_date=payload.start_date,
        proposed_end_date=payload.end_date,
        proposed_total_days=proposed_total,
        challenges_to_shift=challenges_to_shift,
        out_of_range_challenges=out_of_range_challenges,
        affected_submissions_count=affected_submissions_count,
        affected_accepted_submissions_count=affected_accepted_submissions_count,
        requires_confirmation=requires_confirm,
        requires_reason=requires_confirm,
        can_apply=True,
        warnings=warnings,
    )


def update_admin_competition_settings(
    db: Session,
    *,
    admin: Admin,
    payload: AdminCompetitionSettingsUpdateRequest,
    now_utc: datetime,
) -> AdminCompetitionSettingsItem:
    authoritative_utc = ensure_utc(now_utc)
    comp = load_competition_settings_or_404(db)

    old_start = comp.start_date
    old_end = comp.end_date
    new_start = payload.start_date if payload.start_date is not None else comp.start_date
    new_end = payload.end_date if payload.end_date is not None else comp.end_date

    if new_start > new_end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Start date must not be after end date.",
        )

    new_total_days = max(1, (new_end - new_start).days + 1)
    if new_total_days > 366:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Competition duration cannot exceed 366 days.",
        )

    dates_changed = new_start != old_start or new_end != old_end
    dates_locked = comp.event_status in ("active", "completed")
    if dates_locked and dates_changed:
        has_confirm = bool(payload.confirm_date_change)
        has_reason = bool((payload.reason or "").strip())
        if not (has_confirm and has_reason):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Competition start and end dates are locked while event status is '{comp.event_status}' "
                    "unless confirm_date_change=true and a reason are provided."
                ),
            )

    if payload.competition_name is not None:
        comp.competition_name = payload.competition_name.strip()
    if payload.tagline is not None:
        comp.tagline = payload.tagline.strip()
    if payload.conclusion_date is not None:
        comp.conclusion_date = payload.conclusion_date
    elif dates_changed:
        comp.conclusion_date = new_end + timedelta(days=1)

    comp.start_date = new_start
    comp.end_date = new_end

    if payload.winner_announcement_period is not None:
        comp.winner_announcement_period = payload.winner_announcement_period.strip()
    if payload.registration_enabled is not None:
        comp.registration_enabled = payload.registration_enabled
    if payload.event_status is not None:
        comp.event_status = "active" if payload.event_status == "upcoming" else payload.event_status
    if payload.allow_admin_point_adjustments is not None:
        comp.allow_admin_point_adjustments = payload.allow_admin_point_adjustments
    if payload.leaderboard_frozen is not None:
        comp.leaderboard_frozen = payload.leaderboard_frozen
    if payload.supported_languages is not None:
        comp.supported_languages_json = normalize_enabled_languages(payload.supported_languages)

    if dates_changed:
        all_challenges = list(
            db.scalars(
                select(Challenge)
                .where(Challenge.day_number.is_not(None))
                .order_by(Challenge.day_number.asc())
            ).all()
        )
        if all_challenges:
            # Pass 1: temporary non-overlapping dates to satisfy unique challenge_date constraint
            for idx, ch in enumerate(all_challenges):
                ch.challenge_date = date(2099, 1, 1) + timedelta(days=idx)
            db.flush()
            # Pass 2: assign aligned competition dates; preserve out-of-range challenges as draft
            for ch in all_challenges:
                assert ch.day_number is not None
                ch.challenge_date = new_start + timedelta(days=ch.day_number - 1)
                if ch.day_number > new_total_days:
                    ch.schedule_status = "draft"
            db.flush()

        # Recompute derived student streaks from canonical accepted submissions in 1..new_total_days
        ctx = compute_competition_context(comp, authoritative_utc)
        all_students = list(db.scalars(select(Student)).all())
        accepted_rows = db.execute(
            select(Submission.student_id, Submission.competition_day).where(
                Submission.status == "accepted",
                Submission.competition_day <= new_total_days,
            )
        ).all()
        days_by_student: dict[str, set[int]] = {}
        for stu_id, day_num in accepted_rows:
            days_by_student.setdefault(stu_id, set()).add(int(day_num))
        for stu in all_students:
            metrics = compute_accepted_streak_metrics(
                days_by_student.get(stu.id, set()),
                current_day=ctx.current_day,
                total_days=ctx.total_days,
                competition_status=ctx.status,
                is_window_open=ctx.is_submission_window_open,
            )
            stu.current_streak = metrics.current_streak
            stu.longest_streak = metrics.longest_streak

    comp.updated_at = authoritative_utc
    date_note = (
        f", dates={old_start.isoformat()}..{old_end.isoformat()}->{new_start.isoformat()}..{new_end.isoformat()} ({new_total_days} days)"
        if dates_changed
        else ""
    )
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="COMPETITION_DATES_UPDATED" if dates_changed else "SETTINGS_UPDATED",
            module="Competition Settings",
            affected_record=comp.competition_name,
            description=(
                f"{admin.name} updated competition settings "
                f"(status={comp.event_status}, registration={comp.registration_enabled}, "
                f"adjustments={comp.allow_admin_point_adjustments}, frozen={comp.leaderboard_frozen}{date_note})."
            ),
            reason=payload.reason,
        )
    )
    db.commit()
    db.refresh(comp)
    return _to_competition_settings_item(comp, now_utc=authoritative_utc)


def recalculate_scoring_under_active_config(
    db: Session,
    *,
    admin: Admin,
    payload: AdminScoringRecalculateRequest,
    now_utc: datetime,
) -> AdminScoringRecalculatePreviewData:
    """
    Preview or explicitly apply compensating ledger transactions so previously accepted
    submissions match the active scoring configuration without mutating historical rows.
    """
    if payload.confirm and not (payload.reason or "").strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A reason is required to confirm scoring recalculation.",
        )

    authoritative_utc = ensure_utc(now_utc)
    comp_settings = load_competition_settings_or_404(db)
    cfg = load_active_scoring_config(db)

    accepted_subs = list(
        db.scalars(
            select(Submission)
            .options(joinedload(Submission.challenge))
            .where(Submission.status == "accepted")
        ).all()
    )
    sub_ids = [s.id for s in accepted_subs]
    tx_by_sub: dict[str, int] = {}
    if sub_ids:
        tx_rows = list(
            db.scalars(
                select(PointTransaction).where(
                    PointTransaction.related_submission_id.in_(sub_ids),
                    PointTransaction.transaction_type.in_(
                        ("challenge_difficulty", "time_bonus", "manual_adjustment")
                    ),
                )
            ).all()
        )
        for tx in tx_rows:
            if tx.related_submission_id:
                tx_by_sub[tx.related_submission_id] = (
                    tx_by_sub.get(tx.related_submission_id, 0) + int(tx.points)
                )

    deltas: list[tuple[Submission, int]] = []
    affected_students: set[str] = set()
    total_delta = 0

    for sub in accepted_subs:
        if sub.challenge is None:
            continue
        target_diff = resolve_difficulty_points(sub.challenge.difficulty, cfg)
        active_sec = get_student_challenge_active_seconds(
            db, student_id=sub.student_id, challenge_id=sub.challenge_id
        )
        if active_sec == 0 and sub.active_solving_seconds:
            active_sec = int(sub.active_solving_seconds or 0)
        has_arena_time = sub.submission_mode == "coding_arena" or active_sec > 0
        target_time = (
            calculate_coding_active_time_bonus(
                active_sec, scoring_config=cfg, within_window=sub.within_window
            )
            if has_arena_time
            else 0
        )
        current_awarded = tx_by_sub.get(sub.id, 0)
        delta = (target_diff + target_time) - current_awarded
        if delta != 0:
            deltas.append((sub, delta))
            affected_students.add(sub.student_id)
            total_delta += delta

    created_count = 0
    if payload.confirm and deltas:
        for sub, delta in deltas:
            _, created = create_point_transaction_idempotent(
                db,
                student_id=sub.student_id,
                transaction_type="manual_adjustment",
                points=delta,
                description=(
                    f"Scoring recalculation (v{cfg.version}) compensating adjustment for Day {sub.competition_day}"
                ),
                idempotency_key=f"recalc:v{cfg.version}:sub:{sub.id}",
                scoring_config_version=cfg.version,
                related_submission_id=sub.id,
                competition_day=sub.competition_day,
                created_at=authoritative_utc,
            )
            if created:
                created_count += 1

        db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=_role_label(admin.role),
                action="SCORING_RECALCULATED",
                module="Scoring Config",
                affected_record=f"ScoringConfig v{cfg.version}",
                description=(
                    f"{admin.name} applied scoring recalculation under v{cfg.version}: "
                    f"{created_count} compensating ledger entries across {len(affected_students)} student(s), net delta {total_delta:+d} pts."
                ),
                reason=payload.reason,
            )
        )
        db.commit()

    return AdminScoringRecalculatePreviewData(
        active_version=cfg.version,
        affected_submissions_count=len(deltas),
        affected_students_count=len(affected_students),
        total_delta_points=total_delta,
        applied=bool(payload.confirm),
        compensating_transactions_created=created_count,
    )
