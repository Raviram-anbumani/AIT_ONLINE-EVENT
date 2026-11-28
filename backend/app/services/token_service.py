from datetime import timedelta
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    AccountContext,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.db.types import utcnow
from app.models.admin import Admin
from app.models.auth_session import AuthSession
from app.models.student import Student
from app.schemas.auth import TokenPairData


def _refresh_ttl_seconds(remember_me: bool, settings: Settings) -> int:
    days = (
        settings.REMEMBER_ME_REFRESH_DAYS
        if remember_me
        else settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    return max(60, days * 86400)


def revoke_session_family(
    db: Session,
    *,
    family_id: str,
    reason: str,
) -> None:
    """Revoke every token in a compromised or logged-out session family."""
    now = utcnow()
    db.execute(
        update(AuthSession)
        .where(
            AuthSession.family_id == family_id,
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=now, revoked_reason=reason[:120])
    )


def create_session_and_tokens(
    db: Session,
    *,
    account_type: AccountContext,
    account_id: str,
    role: str,
    remember_me: bool,
    settings: Settings,
    device_label: str | None = None,
    ip_address: str | None = None,
    family_id: str | None = None,
    parent_session_id: str | None = None,
) -> tuple[AuthSession, TokenPairData]:
    """Persist a hashed refresh-token session row and mint a context-bound access/refresh pair."""
    now = utcnow()
    active_family_id = family_id or str(uuid.uuid4())
    raw_refresh = generate_refresh_token()
    refresh_hash = hash_refresh_token(
        raw_refresh, account_type=account_type, settings=settings
    )
    refresh_ttl_sec = _refresh_ttl_seconds(remember_me, settings)
    expires_at = now + timedelta(seconds=refresh_ttl_sec)

    session = AuthSession(
        family_id=active_family_id,
        parent_session_id=parent_session_id,
        account_type=account_type,
        student_id=account_id if account_type == "student" else None,
        admin_id=account_id if account_type == "admin" else None,
        refresh_token_hash=refresh_hash,
        remember_me=remember_me,
        device_label=device_label[:160] if device_label else None,
        ip_address=ip_address[:64] if ip_address else None,
        expires_at=expires_at,
        last_used_at=now,
    )
    db.add(session)
    db.flush()

    access_token, access_expires_in = create_access_token(
        subject_id=account_id,
        account_type=account_type,
        role=role,
        family_id=active_family_id,
        settings=settings,
    )

    tokens = TokenPairData(
        access_token=access_token,
        refresh_token=raw_refresh,
        token_type="bearer",
        expires_in=access_expires_in,
        refresh_expires_in=refresh_ttl_sec,
        session_id=session.id,
    )
    return session, tokens


def rotate_refresh_session(
    db: Session,
    *,
    raw_refresh_token: str,
    expected_account_type: AccountContext,
    settings: Settings,
    device_label: str | None = None,
    ip_address: str | None = None,
) -> tuple[Student | Admin, AuthSession, TokenPairData]:
    """
    Transaction-safe refresh token rotation with reuse detection.
    - If a previously rotated refresh token is replayed, revokes the entire token family.
    """
    if not raw_refresh_token or len(raw_refresh_token) < 10:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed refresh token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_hash = hash_refresh_token(
        raw_refresh_token,
        account_type=expected_account_type,
        settings=settings,
    )

    session = db.scalar(
        select(AuthSession)
        .where(AuthSession.refresh_token_hash == token_hash)
        .with_for_update()
    )

    if session is None or session.account_type != expected_account_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    now = utcnow()

    # Reuse detection: an already-rotated token was presented again
    if session.rotated_at is not None:
        revoke_session_family(
            db,
            family_id=session.family_id,
            reason="refresh_token_reuse_detected",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. Session revoked; please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if session.expires_at <= now:
        session.revoked_at = now
        session.revoked_reason = "expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if expected_account_type == "student":
        account = db.get(Student, session.student_id)
        if account is None:
            revoke_session_family(db, family_id=session.family_id, reason="account_missing")
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Student account no longer exists.",
            )
        if account.account_status != "active":
            revoke_session_family(db, family_id=session.family_id, reason="account_suspended")
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your student account has been suspended. Please contact club organizers.",
            )
        role = "student"
        account_id = account.id
    else:
        account = db.get(Admin, session.admin_id)
        if account is None:
            revoke_session_family(db, family_id=session.family_id, reason="account_missing")
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Administrator account no longer exists.",
            )
        if not account.is_active:
            revoke_session_family(db, family_id=session.family_id, reason="account_inactive")
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Administrator account is inactive.",
            )
        role = account.role
        account_id = account.id

    # Atomic compare-and-set rotation guard against concurrent refresh race
    cas = db.execute(
        update(AuthSession)
        .where(
            AuthSession.id == session.id,
            AuthSession.rotated_at.is_(None),
            AuthSession.revoked_at.is_(None),
        )
        .values(rotated_at=now, last_used_at=now)
    )
    if cas.rowcount != 1:
        revoke_session_family(
            db,
            family_id=session.family_id,
            reason="concurrent_refresh_reuse",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. Session revoked; please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    new_session, tokens = create_session_and_tokens(
        db,
        account_type=expected_account_type,
        account_id=account_id,
        role=role,
        remember_me=session.remember_me,
        settings=settings,
        device_label=device_label or session.device_label,
        ip_address=ip_address or session.ip_address,
        family_id=session.family_id,
        parent_session_id=session.id,
    )
    db.commit()
    return account, new_session, tokens


def revoke_session_by_logout(
    db: Session,
    *,
    account_type: AccountContext,
    settings: Settings,
    raw_refresh_token: str | None = None,
    family_id: str | None = None,
    account_id: str | None = None,
) -> str | None:
    """Revoke an active session family via refresh token and/or authenticated session family."""
    target_family_id: str | None = None

    if raw_refresh_token:
        token_hash = hash_refresh_token(
            raw_refresh_token,
            account_type=account_type,
            settings=settings,
        )
        row = db.scalar(
            select(AuthSession).where(
                AuthSession.refresh_token_hash == token_hash,
                AuthSession.account_type == account_type,
                AuthSession.revoked_at.is_(None),
            )
        )
        if row is not None:
            if account_id is not None:
                owner_id = row.student_id if account_type == "student" else row.admin_id
                if owner_id != account_id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Cannot revoke a session owned by another account.",
                    )
            target_family_id = row.family_id

    if target_family_id is None and family_id and account_id:
        owner_filter = (
            AuthSession.student_id == account_id
            if account_type == "student"
            else AuthSession.admin_id == account_id
        )
        existing = db.scalar(
            select(AuthSession).where(
                AuthSession.family_id == family_id,
                AuthSession.account_type == account_type,
                AuthSession.revoked_at.is_(None),
                owner_filter,
            )
        )
        if existing is not None:
            target_family_id = family_id

    if target_family_id is None:
        return None

    revoke_session_family(db, family_id=target_family_id, reason="user_logout")
    db.commit()
    return target_family_id
