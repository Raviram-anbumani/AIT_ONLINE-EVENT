from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.rbac import AdminRole, get_admin_permissions
from app.core.security import hash_password, verify_password
from app.db.types import utcnow
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.competition import CompetitionSettings
from app.models.student import Student
from app.schemas.auth import (
    AdminAuthData,
    AdminLoginRequest,
    StudentAuthData,
    StudentLoginRequest,
    StudentRegisterRequest,
)
from app.services.daily_login_service import record_daily_login_if_active
from app.services.token_service import create_session_and_tokens


def _role_display_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def register_student(
    db: Session,
    *,
    payload: StudentRegisterRequest,
    settings: Settings,
    device_label: str | None = None,
    ip_address: str | None = None,
) -> StudentAuthData:
    comp_settings = db.scalar(select(CompetitionSettings).limit(1))
    if comp_settings is not None and not comp_settings.registration_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="New student registration is currently closed by the competition organizers.",
        )

    existing_email = db.scalar(
        select(Student).where(func.lower(Student.email) == payload.email)
    )
    if existing_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student account with this email address already exists.",
        )

    existing_reg = db.scalar(
        select(Student).where(func.upper(Student.reg_no) == payload.reg_no)
    )
    if existing_reg is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student account with this registration number already exists.",
        )

    now = utcnow()
    student = Student(
        name=payload.name,
        reg_no=payload.reg_no,
        email=payload.email,
        college=payload.college,
        department=payload.department,
        year=payload.year,
        leetcode_username=payload.leetcode_username or "",
        password_hash=hash_password(payload.password),
        avatar_color="#7357E8",
        account_status="active",
        is_demo=False,
        last_login_at=now,
    )
    db.add(student)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student account with this email or registration number already exists.",
        ) from exc

    _, tokens = create_session_and_tokens(
        db,
        account_type="student",
        account_id=student.id,
        role="student",
        remember_me=True,
        settings=settings,
        device_label=device_label,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(student)

    return StudentAuthData(student=student, tokens=tokens)


def login_student(
    db: Session,
    *,
    payload: StudentLoginRequest,
    settings: Settings,
    device_label: str | None = None,
    ip_address: str | None = None,
    now_utc: datetime | None = None,
    track_daily_login: bool = False,
) -> StudentAuthData:
    identifier_lower = payload.email.lower()
    identifier_upper = payload.email.upper()

    student = db.scalar(
        select(Student).where(
            or_(
                func.lower(Student.email) == identifier_lower,
                func.upper(Student.reg_no) == identifier_upper,
                (Student.leetcode_username != "")
                & (func.lower(Student.leetcode_username) == identifier_lower),
            )
        )
    )

    if student is None or not verify_password(payload.password, student.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if student.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your student account has been suspended. Please contact club organizers.",
        )

    student.last_login_at = utcnow()
    if track_daily_login:
        record_daily_login_if_active(
            db,
            student=student,
            now_utc=now_utc or utcnow(),
        )
    _, tokens = create_session_and_tokens(
        db,
        account_type="student",
        account_id=student.id,
        role="student",
        remember_me=payload.remember,
        settings=settings,
        device_label=device_label,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(student)

    return StudentAuthData(student=student, tokens=tokens)


def login_admin(
    db: Session,
    *,
    payload: AdminLoginRequest,
    settings: Settings,
    device_label: str | None = None,
    ip_address: str | None = None,
) -> AdminAuthData:
    admin = db.scalar(select(Admin).where(func.lower(Admin.email) == payload.email))

    if admin is None or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not admin.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account is inactive.",
        )

    now = utcnow()
    admin.last_login_at = now

    _, tokens = create_session_and_tokens(
        db,
        account_type="admin",
        account_id=admin.id,
        role=admin.role,
        remember_me=payload.remember,
        settings=settings,
        device_label=device_label,
        ip_address=ip_address,
    )

    role_label = _role_display_label(admin.role)
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=role_label,
            action="ADMIN_LOGIN",
            module="Authentication",
            affected_record=admin.email,
            description=f"{admin.name} ({role_label}) signed in to Admin Console.",
        )
    )

    comp_settings = db.scalar(select(CompetitionSettings).limit(1))
    permissions = get_admin_permissions(admin.role, comp_settings)

    db.commit()
    db.refresh(admin)

    return AdminAuthData(admin=admin, permissions=permissions, tokens=tokens)


def record_admin_logout_audit(db: Session, *, admin: Admin) -> None:
    role_label = _role_display_label(admin.role)
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=role_label,
            action="ADMIN_LOGOUT",
            module="Authentication",
            affected_record=admin.email,
            description=f"{admin.name} signed out of Admin Console.",
        )
    )
    db.commit()
