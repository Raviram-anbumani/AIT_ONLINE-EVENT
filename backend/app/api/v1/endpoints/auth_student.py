from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import (
    _verify_active_session_family,
    get_current_student,
    student_bearer_scheme,
)
from app.core.rate_limiter import enforce_auth_rate_limit
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.student import Student
from app.schemas.auth import (
    RefreshTokenRequest,
    StudentAuthData,
    StudentLoginRequest,
    StudentMeData,
    StudentRegisterRequest,
)
from app.schemas.common import ApiResponse
from app.services.auth_service import login_student, register_student
from app.api.v1.endpoints.student_competition import build_student_profile_data
from app.services.token_service import revoke_session_by_logout, rotate_refresh_session

STUDENT_REFRESH_COOKIE_NAME = "dec_dash_student_refresh"
STUDENT_COOKIE_PATH = "/api/v1/auth/student"

router = APIRouter(prefix="/auth/student", tags=["Student Authentication"])


def _set_student_refresh_cookie(
    response: Response,
    *,
    refresh_token: str,
    max_age_sec: int,
    settings: Settings,
) -> None:
    response.set_cookie(
        key=STUDENT_REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=max_age_sec,
        path=STUDENT_COOKIE_PATH,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
    )


def _clear_student_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=STUDENT_REFRESH_COOKIE_NAME,
        path=STUDENT_COOKIE_PATH,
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
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[StudentAuthData],
    dependencies=[Depends(enforce_auth_rate_limit("student_register"))],
)
def student_register(
    payload: StudentRegisterRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[StudentAuthData]:
    data = register_student(
        db,
        payload=payload,
        settings=settings,
        device_label=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_student_refresh_cookie(
        response,
        refresh_token=data.tokens.refresh_token,
        max_age_sec=data.tokens.refresh_expires_in,
        settings=settings,
    )
    return ApiResponse(
        success=True,
        message="Student account registered successfully.",
        data=data,
    )


@router.post(
    "/login",
    response_model=ApiResponse[StudentAuthData],
    dependencies=[Depends(enforce_auth_rate_limit("student_login"))],
)
def student_login(
    payload: StudentLoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[StudentAuthData]:
    data = login_student(
        db,
        payload=payload,
        settings=settings,
        device_label=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_student_refresh_cookie(
        response,
        refresh_token=data.tokens.refresh_token,
        max_age_sec=data.tokens.refresh_expires_in,
        settings=settings,
    )
    return ApiResponse(
        success=True,
        message="Signed in successfully.",
        data=data,
    )


@router.get("/me", response_model=ApiResponse[StudentMeData])
def student_me(
    current_student: Annotated[Student, Depends(get_current_student)],
) -> ApiResponse[StudentMeData]:
    return ApiResponse(
        success=True,
        message="Authenticated student profile retrieved.",
        data=build_student_profile_data(current_student),
    )


@router.post(
    "/refresh",
    response_model=ApiResponse[StudentAuthData],
    dependencies=[Depends(enforce_auth_rate_limit("student_refresh"))],
)
def student_refresh(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    payload: RefreshTokenRequest | None = Body(default=None),
) -> ApiResponse[StudentAuthData]:
    body_token = payload.refresh_token if payload else None
    cookie_token = request.cookies.get(STUDENT_REFRESH_COOKIE_NAME)
    _enforce_cookie_origin_if_needed(
        request,
        using_cookie_token=(body_token is None and cookie_token is not None),
        settings=settings,
    )
    raw_token = body_token or cookie_token
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        student, _, tokens = rotate_refresh_session(
            db,
            raw_refresh_token=raw_token,
            expected_account_type="student",
            settings=settings,
            device_label=request.headers.get("user-agent"),
            ip_address=request.client.host if request.client else None,
        )
    except HTTPException:
        _clear_student_refresh_cookie(response, settings)
        raise

    _set_student_refresh_cookie(
        response,
        refresh_token=tokens.refresh_token,
        max_age_sec=tokens.refresh_expires_in,
        settings=settings,
    )
    return ApiResponse(
        success=True,
        message="Student session tokens rotated successfully.",
        data=StudentAuthData(student=student, tokens=tokens),
    )


@router.post("/logout", response_model=ApiResponse[None])
def student_logout(
    request: Request,
    response: Response,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(student_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    payload: RefreshTokenRequest | None = Body(default=None),
) -> ApiResponse[None]:
    body_token = payload.refresh_token if payload else None
    cookie_token = request.cookies.get(STUDENT_REFRESH_COOKIE_NAME)
    _enforce_cookie_origin_if_needed(
        request,
        using_cookie_token=(credentials is None and body_token is None and cookie_token is not None),
        settings=settings,
    )
    raw_refresh = body_token or cookie_token

    account_id: str | None = None
    family_id: str | None = None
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
                expected_account_type="student",
                settings=settings,
            )
        except InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired student access token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        account_id = decoded.get("sub")
        family_id = decoded.get("fam")
        _verify_active_session_family(
            db,
            family_id=family_id,
            account_type="student",
            account_id=account_id or "",
        )

    if not raw_refresh and not family_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Active session or refresh token required to log out.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    revoked_family = revoke_session_by_logout(
        db,
        account_type="student",
        settings=settings,
        raw_refresh_token=raw_refresh,
        family_id=family_id,
        account_id=account_id,
    )
    _clear_student_refresh_cookie(response, settings)

    if revoked_family is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or already revoked refresh session.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return ApiResponse(
        success=True,
        message="Signed out and session revoked.",
        data=None,
    )
