from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import (
    _verify_active_session_family,
    admin_bearer_scheme,
    get_current_admin,
    require_admin_or_super_admin,
    require_permission,
    require_super_admin,
)
from app.core.rate_limiter import enforce_auth_rate_limit
from app.core.rbac import Permission, get_admin_permissions
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.admin import Admin
from app.models.competition import CompetitionSettings
from app.schemas.auth import (
    AdminAuthData,
    AdminLoginRequest,
    AdminMeData,
    RbacStatusData,
    RefreshTokenRequest,
)
from app.schemas.common import ApiResponse
from app.services.auth_service import login_admin, record_admin_logout_audit
from app.services.token_service import revoke_session_by_logout, rotate_refresh_session

ADMIN_REFRESH_COOKIE_NAME = "dec_dash_admin_refresh"
ADMIN_COOKIE_PATH = "/api/v1/auth/admin"

router = APIRouter(prefix="/auth/admin", tags=["Admin Authentication"])


def _set_admin_refresh_cookie(
    response: Response,
    *,
    refresh_token: str,
    max_age_sec: int,
    settings: Settings,
) -> None:
    response.set_cookie(
        key=ADMIN_REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=max_age_sec,
        path=ADMIN_COOKIE_PATH,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
    )


def _clear_admin_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=ADMIN_REFRESH_COOKIE_NAME,
        path=ADMIN_COOKIE_PATH,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
    )


def _enforce_cookie_origin_if_needed(
    request: Request,
    *,
    using_cookie_token: bool,
    settings: Settings,
) -> None:
    if not using_cookie_token:
        return
    origin = request.headers.get("origin")
    if origin and origin not in settings.frontend_origins_list:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-origin cookie request rejected.",
        )


@router.post(
    "/login",
    response_model=ApiResponse[AdminAuthData],
    dependencies=[Depends(enforce_auth_rate_limit("admin_login"))],
)
def admin_login(
    payload: AdminLoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[AdminAuthData]:
    data = login_admin(
        db,
        payload=payload,
        settings=settings,
        device_label=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_admin_refresh_cookie(
        response,
        refresh_token=data.tokens.refresh_token,
        max_age_sec=data.tokens.refresh_expires_in,
        settings=settings,
    )
    return ApiResponse(
        success=True,
        message="Administrator signed in successfully.",
        data=data,
    )


@router.get("/me", response_model=ApiResponse[AdminMeData])
def admin_me(
    current_admin: Annotated[Admin, Depends(get_current_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AdminMeData]:
    comp_settings = db.scalar(select(CompetitionSettings).limit(1))
    permissions = get_admin_permissions(current_admin.role, comp_settings)
    return ApiResponse(
        success=True,
        message="Authenticated administrator profile retrieved.",
        data=AdminMeData(admin=current_admin, permissions=permissions),
    )


@router.post(
    "/refresh",
    response_model=ApiResponse[AdminAuthData],
    dependencies=[Depends(enforce_auth_rate_limit("admin_refresh"))],
)
def admin_refresh(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    payload: RefreshTokenRequest | None = Body(default=None),
) -> ApiResponse[AdminAuthData]:
    body_token = payload.refresh_token if payload else None
    cookie_token = request.cookies.get(ADMIN_REFRESH_COOKIE_NAME)
    _enforce_cookie_origin_if_needed(
        request,
        using_cookie_token=(body_token is None and cookie_token is not None),
        settings=settings,
    )
    raw_token = body_token or cookie_token
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator refresh token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        admin, _, tokens = rotate_refresh_session(
            db,
            raw_refresh_token=raw_token,
            expected_account_type="admin",
            settings=settings,
            device_label=request.headers.get("user-agent"),
            ip_address=request.client.host if request.client else None,
        )
    except HTTPException:
        _clear_admin_refresh_cookie(response, settings)
        raise

    comp_settings = db.scalar(select(CompetitionSettings).limit(1))
    permissions = get_admin_permissions(admin.role, comp_settings)

    _set_admin_refresh_cookie(
        response,
        refresh_token=tokens.refresh_token,
        max_age_sec=tokens.refresh_expires_in,
        settings=settings,
    )
    return ApiResponse(
        success=True,
        message="Administrator session tokens rotated successfully.",
        data=AdminAuthData(admin=admin, permissions=permissions, tokens=tokens),
    )


@router.post("/logout", response_model=ApiResponse[None])
def admin_logout(
    request: Request,
    response: Response,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(admin_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    payload: RefreshTokenRequest | None = Body(default=None),
) -> ApiResponse[None]:
    body_token = payload.refresh_token if payload else None
    cookie_token = request.cookies.get(ADMIN_REFRESH_COOKIE_NAME)
    _enforce_cookie_origin_if_needed(
        request,
        using_cookie_token=(credentials is None and body_token is None and cookie_token is not None),
        settings=settings,
    )
    raw_refresh = body_token or cookie_token

    account_id: str | None = None
    family_id: str | None = None
    admin_obj: Admin | None = None

    if credentials is not None:
        if credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication scheme.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            decoded = decode_access_token(
                credentials.credentials,
                expected_account_type="admin",
                settings=settings,
            )
        except InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired administrator access token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        account_id = decoded.get("sub")
        family_id = decoded.get("fam")
        _verify_active_session_family(
            db,
            family_id=family_id,
            account_type="admin",
            account_id=account_id or "",
        )
        admin_obj = db.get(Admin, account_id)

    if not raw_refresh and not family_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Active administrator session or refresh token required to log out.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    revoked_family = revoke_session_by_logout(
        db,
        account_type="admin",
        settings=settings,
        raw_refresh_token=raw_refresh,
        family_id=family_id,
        account_id=account_id,
    )
    _clear_admin_refresh_cookie(response, settings)

    if revoked_family is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or already revoked administrator session.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if admin_obj is not None:
        record_admin_logout_audit(db, admin=admin_obj)

    return ApiResponse(
        success=True,
        message="Administrator signed out and session revoked.",
        data=None,
    )


# Stage 3 RBAC verification endpoints (protected solely by backend dependencies)
@router.get("/rbac/admin-check", response_model=ApiResponse[RbacStatusData])
def verify_admin_rbac_access(
    current_admin: Annotated[Admin, Depends(require_admin_or_super_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[RbacStatusData]:
    comp_settings = db.scalar(select(CompetitionSettings).limit(1))
    return ApiResponse(
        success=True,
        message="Admin RBAC scope authorized.",
        data=RbacStatusData(
            admin_id=current_admin.id,
            role=current_admin.role,
            checked_scope="admin_or_super_admin",
            permissions=get_admin_permissions(current_admin.role, comp_settings),
        ),
    )


@router.get("/rbac/super-admin-check", response_model=ApiResponse[RbacStatusData])
def verify_super_admin_rbac_access(
    current_admin: Annotated[Admin, Depends(require_super_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[RbacStatusData]:
    comp_settings = db.scalar(select(CompetitionSettings).limit(1))
    return ApiResponse(
        success=True,
        message="Super Admin RBAC scope authorized.",
        data=RbacStatusData(
            admin_id=current_admin.id,
            role=current_admin.role,
            checked_scope="super_admin_only",
            permissions=get_admin_permissions(current_admin.role, comp_settings),
        ),
    )


@router.get("/rbac/permission-adjustments-check", response_model=ApiResponse[RbacStatusData])
def verify_point_adjustment_permission_access(
    current_admin: Annotated[
        Admin, Depends(require_permission(Permission.PERFORM_POINT_ADJUSTMENTS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[RbacStatusData]:
    comp_settings = db.scalar(select(CompetitionSettings).limit(1))
    return ApiResponse(
        success=True,
        message="Point adjustment permission authorized.",
        data=RbacStatusData(
            admin_id=current_admin.id,
            role=current_admin.role,
            checked_scope=Permission.PERFORM_POINT_ADJUSTMENTS.value,
            permissions=get_admin_permissions(current_admin.role, comp_settings),
        ),
    )
