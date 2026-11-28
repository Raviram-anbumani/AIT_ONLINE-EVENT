from datetime import datetime
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dev_clock import get_effective_now_utc
from app.core.rbac import AdminRole, Permission, has_permission
from app.core.security import decode_access_token
from app.db.session import get_db
from app.db.types import utcnow
from app.models.admin import Admin
from app.models.auth_session import AuthSession
from app.models.competition import CompetitionSettings
from app.models.student import Student

student_bearer_scheme = HTTPBearer(auto_error=False, scheme_name="StudentBearerAuth")
admin_bearer_scheme = HTTPBearer(auto_error=False, scheme_name="AdminBearerAuth")


def get_authoritative_now(
    settings: Annotated[Settings, Depends(get_settings)],
) -> datetime:
    """Dependency returning current server UTC time (or isolated dev clock when Super Admin enables it)."""
    return get_effective_now_utc(settings)


def _unauthorized(detail: str = "Authentication credentials are missing or invalid.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _verify_active_session_family(
    db: Session,
    *,
    family_id: str | None,
    account_type: str,
    account_id: str,
) -> None:
    if not family_id:
        raise _unauthorized("Session binding claim is missing from token.")

    now = utcnow()
    owner_filter = (
        AuthSession.student_id == account_id
        if account_type == "student"
        else AuthSession.admin_id == account_id
    )
    active_session = db.scalar(
        select(AuthSession).where(
            AuthSession.family_id == family_id,
            AuthSession.account_type == account_type,
            owner_filter,
            AuthSession.revoked_at.is_(None),
            AuthSession.rotated_at.is_(None),
            AuthSession.expires_at > now,
        )
    )
    if active_session is None:
        raise _unauthorized("Session is revoked or expired. Please sign in again.")


def get_current_student(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(student_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Student:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Missing student authentication token.")

    try:
        payload = decode_access_token(
            credentials.credentials,
            expected_account_type="student",
            settings=settings,
        )
    except InvalidTokenError as exc:
        raise _unauthorized("Invalid or expired student access token.") from exc

    student_id = payload.get("sub")
    if not student_id:
        raise _unauthorized("Invalid student token payload.")

    _verify_active_session_family(
        db,
        family_id=payload.get("fam"),
        account_type="student",
        account_id=student_id,
    )

    student = db.get(Student, student_id)
    if student is None:
        raise _unauthorized("Student account no longer exists.")

    if student.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your student account has been suspended. Please contact club organizers.",
        )

    return student


def get_current_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(admin_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Admin:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Missing administrator authentication token.")

    try:
        payload = decode_access_token(
            credentials.credentials,
            expected_account_type="admin",
            settings=settings,
        )
    except InvalidTokenError as exc:
        raise _unauthorized("Invalid or expired administrator access token.") from exc

    admin_id = payload.get("sub")
    if not admin_id:
        raise _unauthorized("Invalid administrator token payload.")

    _verify_active_session_family(
        db,
        family_id=payload.get("fam"),
        account_type="admin",
        account_id=admin_id,
    )

    admin = db.get(Admin, admin_id)
    if admin is None:
        raise _unauthorized("Administrator account no longer exists.")

    if not admin.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account is inactive.",
        )

    if admin.role not in {AdminRole.SUPER_ADMIN.value, AdminRole.ADMIN.value}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role is not recognized.",
        )

    return admin


def require_admin_or_super_admin(
    admin: Annotated[Admin, Depends(get_current_admin)],
) -> Admin:
    return admin


def require_super_admin(
    admin: Annotated[Admin, Depends(get_current_admin)],
) -> Admin:
    if admin.role != AdminRole.SUPER_ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Admin privileges are required for this operation.",
        )
    return admin


def require_permission(permission: Permission | str):
    """Build a FastAPI dependency enforcing granular RBAC against live DB role & settings."""

    def _permission_dependency(
        admin: Annotated[Admin, Depends(get_current_admin)],
        db: Annotated[Session, Depends(get_db)],
    ) -> Admin:
        comp_settings = db.scalar(select(CompetitionSettings).limit(1))
        if not has_permission(admin.role, permission, comp_settings):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return admin

    return _permission_dependency
