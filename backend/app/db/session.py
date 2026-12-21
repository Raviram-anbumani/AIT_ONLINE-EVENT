from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import BACKEND_ROOT, get_settings

settings = get_settings()


def _resolve_sqlite_url(database_url: str) -> str:
    """Resolve relative SQLite paths cleanly against BACKEND_ROOT and ensure parent dirs exist."""
    url = make_url(database_url)
    if not url.drivername.startswith("sqlite"):
        return database_url
    db_path = url.database
    if not db_path or db_path == ":memory:":
        return database_url

    p = Path(db_path)
    if not p.is_absolute():
        p = (BACKEND_ROOT / p).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    return str(url.set(database=str(p)))


def _build_engine_kwargs(database_url: str) -> dict:
    kwargs: dict = {
        "pool_pre_ping": True,
    }
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
        # Avoid choking on simultaneous student autosaves/submissions in single-process FastAPI.
        if ":memory:" not in database_url:
            kwargs["pool_size"] = 10
            kwargs["max_overflow"] = 20
            kwargs["pool_timeout"] = 30
    else:
        kwargs["connect_args"] = {"connect_timeout": 3}
        kwargs["pool_recycle"] = 1800
        kwargs["pool_size"] = 10
        kwargs["max_overflow"] = 20
    return kwargs


RESOLVED_DATABASE_URL = _resolve_sqlite_url(settings.DATABASE_URL)
engine = create_engine(RESOLVED_DATABASE_URL, **_build_engine_kwargs(RESOLVED_DATABASE_URL))

if RESOLVED_DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _configure_sqlite_pragmas(dbapi_conn, _connection_record) -> None:
        cursor = dbapi_conn.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=30000;")
            cursor.execute("PRAGMA temp_store=MEMORY;")
            cursor.execute("PRAGMA wal_autocheckpoint=1000;")
        finally:
            cursor.close()

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy session per HTTP request, rolling back on error."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def ensure_sqlite_submission_timer_columns() -> None:
    """Safely and idempotently add cumulative timer columns on existing SQLite DBs."""
    if not RESOLVED_DATABASE_URL.startswith("sqlite"):
        return
    with engine.begin() as conn:
        table_exists = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='submissions'")
        ).fetchone()
        if not table_exists:
            return
        existing_cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(submissions)")).fetchall()
        }
        if "exit_modal_seconds" not in existing_cols:
            conn.execute(
                text(
                    "ALTER TABLE submissions "
                    "ADD COLUMN exit_modal_seconds INTEGER NOT NULL DEFAULT 0"
                )
            )
        if "total_time_seconds" not in existing_cols:
            conn.execute(
                text(
                    "ALTER TABLE submissions "
                    "ADD COLUMN total_time_seconds INTEGER NOT NULL DEFAULT 0"
                )
            )


def check_db_connectivity() -> tuple[bool, str]:
    """Verify live database connectivity without exposing sensitive credentials."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "connected"
    except Exception as exc:  # pragma: no cover - defensive runtime check
        return False, exc.__class__.__name__
