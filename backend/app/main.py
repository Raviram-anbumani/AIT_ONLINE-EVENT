import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

logger = logging.getLogger("decanddash")

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.time_ist import get_authoritative_now_utc, to_ist
from app.db.session import check_db_connectivity, ensure_sqlite_submission_timer_columns

settings = get_settings()

ensure_sqlite_submission_timer_columns()

if settings.is_production:
    if (
        settings.JWT_SECRET_KEY.startswith("dev-insecure")
        or settings.JWT_REFRESH_SECRET_KEY.startswith("dev-insecure")
    ):
        logger.warning(
            "SECURITY WARNING: Default insecure JWT secret(s) detected in production! "
            "Set strong JWT_SECRET_KEY and JWT_REFRESH_SECRET_KEY environment variables."
        )
    if "*" in settings.frontend_origins_list:
        logger.warning(
            "SECURITY WARNING: Wildcard '*' in FRONTEND_ORIGINS is incompatible with allow_credentials=True."
        )
    if settings.DATABASE_URL.startswith("sqlite") and ":////" not in settings.DATABASE_URL:
        logger.warning(
            "STORAGE WARNING: Relative SQLite DATABASE_URL detected in production. "
            "Use an absolute persistent volume path such as sqlite:////data/decanddash.db on Railway."
        )

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Authoritative FastAPI + MySQL backend for Dec&Dash (30 Days. 30 Problems. Endless Progress.)",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": str(exc.detail) if exc.detail else "Request failed.",
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    sanitized_errors = []
    first_message = "Validation error."
    for idx, err in enumerate(exc.errors()):
        loc = [str(part) for part in err.get("loc", []) if part != "body"]
        msg = str(err.get("msg", "Invalid input."))
        if msg.startswith("Value error, "):
            msg = msg.removeprefix("Value error, ")
        if idx == 0:
            field_label = ".".join(loc)
            first_message = f"{field_label}: {msg}" if field_label else msg
        sanitized_errors.append({"loc": loc, "msg": msg})

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "success": False,
            "message": first_message,
            "errors": sanitized_errors,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "Unhandled exception on %s %s", request.method, request.url.path, exc_info=exc
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "message": "An unexpected internal error occurred.",
        },
    )


@app.get("/health", tags=["Health"])
def root_health_check() -> dict:
    db_ok, db_detail = check_db_connectivity()
    now_ist = to_ist(get_authoritative_now_utc())
    return {
        "status": "ok" if db_ok else "degraded",
        "environment": settings.ENVIRONMENT,
        "database": db_detail,
        "timezone": settings.TIMEZONE,
        "server_time_ist": now_ist.isoformat(),
    }


@app.get(f"{settings.API_V1_PREFIX}/health", tags=["Health"])
def health_check() -> dict:
    db_ok, db_detail = check_db_connectivity()
    now_ist = to_ist(get_authoritative_now_utc())
    return {
        "status": "ok" if db_ok else "degraded",
        "environment": settings.ENVIRONMENT,
        "database": db_detail,
        "timezone": settings.TIMEZONE,
        "server_time_ist": now_ist.isoformat(),
    }


app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)
