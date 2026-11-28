from datetime import date, datetime, timedelta
import math
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.dev_clock import get_dev_clock_status
from app.core.rbac import AdminRole
from app.core.time_ist import compute_competition_context, ensure_utc, get_submission_window_bounds
from app.db.validators import (
    validate_streak_milestones_config,
    validate_time_bonus_intervals_config,
)
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.point_adjustment import PointAdjustment
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.admin_management import (
    AdminAuditLogItem,
    AdminCompetitionSettingsItem,
    AdminCompetitionSettingsUpdateRequest,
    AdminDashboardData,
    AdminPointAdjustmentCreateRequest,
    AdminPointAdjustmentItem,
    AdminScoringConfigCreateRequest,
    PaginatedAdminAuditLogsData,
    PaginatedAdminPointAdjustmentsData,
    ScoringConfigItem,
)
from app.services.competition_service import load_competition_settings_or_404
from app.services.points_service import get_student_point_breakdown, load_active_scoring_config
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
        streak_milestones=list(cfg.streak_milestones_json),
        time_bonus_intervals=list(cfg.time_bonus_intervals_json),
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

    intervals = validate_time_bonus_intervals_config(
        [item.model_dump() for item in payload.time_bonus_intervals],
        require_full_day=True,
    )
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
        streak_milestones_json=milestones,
        time_bonus_intervals_json=intervals,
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

    validate_time_bonus_intervals_config(
        target.time_bonus_intervals_json, require_full_day=True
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

    challenge_status_rows = db.execute(
        select(Challenge.schedule_status, func.count(Challenge.id)).group_by(
            Challenge.schedule_status
        )
    ).all()
    ch_counts = {str(st): int(cnt or 0) for st, cnt in challenge_status_rows}
    published_challenges = 0
    if ctx.visible_max_date is not None:
        published_challenges = int(
            db.scalar(
                select(func.count(Challenge.id)).where(
                    Challenge.schedule_status == "scheduled",
                    Challenge.challenge_date >= comp_settings.start_date,
                    Challenge.challenge_date <= ctx.visible_max_date,
                )
            )
            or 0
        )

    sub_status_rows = db.execute(
        select(Submission.status, func.count(Submission.id)).group_by(
            Submission.status
        )
    ).all()
    sub_counts = {str(st): int(cnt or 0) for st, cnt in sub_status_rows}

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
            .options(
                joinedload(Submission.student),
                joinedload(Submission.challenge),
                joinedload(Submission.reviewed_by_admin),
            )
            .order_by(Submission.submitted_at.desc())
            .limit(10)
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
        scheduled_challenges=ch_counts.get("scheduled", 0),
        draft_challenges=ch_counts.get("draft", 0),
        published_challenges=published_challenges,
        pending_submissions=sub_counts.get("pending", 0),
        accepted_submissions=sub_counts.get("accepted", 0),
        rejected_submissions=sub_counts.get("rejected", 0),
        total_points_awarded=total_points_awarded,
        recent_admin_activity=[_to_audit_log_item(row) for row in recent_audit_rows],
        recent_submissions=[
            _to_admin_submission_item(row, tz_name=tz_name) for row in recent_sub_rows
        ],
    )


# ---------------------------------------------------------------------------
# Competition Settings
# ---------------------------------------------------------------------------
def _to_competition_settings_item(comp) -> AdminCompetitionSettingsItem:
    return AdminCompetitionSettingsItem(
        id=comp.id,
        competition_name=comp.competition_name,
        tagline=comp.tagline,
        start_date=comp.start_date,
        end_date=comp.end_date,
        conclusion_date=comp.conclusion_date,
        winner_announcement_period=comp.winner_announcement_period,
        timezone=comp.timezone,
        submission_window_start=comp.submission_window_start.strftime("%H:%M:%S"),
        submission_window_end=comp.submission_window_end.strftime("%H:%M:%S"),
        registration_enabled=bool(comp.registration_enabled),
        event_status=comp.event_status,  # type: ignore[arg-type]
        allow_admin_point_adjustments=bool(comp.allow_admin_point_adjustments),
        leaderboard_frozen=bool(comp.leaderboard_frozen),
        updated_at=ensure_utc(comp.updated_at),
    )


def get_admin_competition_settings(db: Session) -> AdminCompetitionSettingsItem:
    comp = load_competition_settings_or_404(db)
    return _to_competition_settings_item(comp)


def update_admin_competition_settings(
    db: Session,
    *,
    admin: Admin,
    payload: AdminCompetitionSettingsUpdateRequest,
    now_utc: datetime,
) -> AdminCompetitionSettingsItem:
    authoritative_utc = ensure_utc(now_utc)
    comp = load_competition_settings_or_404(db)

    dates_locked = comp.event_status in ("active", "completed")
    if dates_locked and (
        (payload.start_date is not None and payload.start_date != comp.start_date)
        or (payload.end_date is not None and payload.end_date != comp.end_date)
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Competition start and end dates are locked while event status is '{comp.event_status}'."
            ),
        )

    new_start = payload.start_date if payload.start_date is not None else comp.start_date
    new_end = payload.end_date if payload.end_date is not None else comp.end_date
    if new_start > new_end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Start date must not be after end date.",
        )

    if payload.competition_name is not None:
        comp.competition_name = payload.competition_name.strip()
    if payload.tagline is not None:
        comp.tagline = payload.tagline.strip()
    if payload.start_date is not None:
        comp.start_date = payload.start_date
    if payload.end_date is not None:
        comp.end_date = payload.end_date
    if payload.conclusion_date is not None:
        comp.conclusion_date = payload.conclusion_date
    if payload.winner_announcement_period is not None:
        comp.winner_announcement_period = payload.winner_announcement_period.strip()
    if payload.registration_enabled is not None:
        comp.registration_enabled = payload.registration_enabled
    if payload.event_status is not None:
        comp.event_status = payload.event_status
    if payload.allow_admin_point_adjustments is not None:
        comp.allow_admin_point_adjustments = payload.allow_admin_point_adjustments
    if payload.leaderboard_frozen is not None:
        comp.leaderboard_frozen = payload.leaderboard_frozen

    comp.updated_at = authoritative_utc
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="SETTINGS_UPDATED",
            module="Competition Settings",
            affected_record=comp.competition_name,
            description=(
                f"{admin.name} updated competition settings "
                f"(status={comp.event_status}, registration={comp.registration_enabled}, "
                f"adjustments={comp.allow_admin_point_adjustments}, frozen={comp.leaderboard_frozen})."
            ),
            reason=payload.reason,
        )
    )
    db.commit()
    db.refresh(comp)
    return _to_competition_settings_item(comp)
