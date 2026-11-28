"""Isolated Pytest fixtures (never mutates development MySQL database)."""

from collections.abc import Generator
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import BACKEND_ROOT, Settings, get_settings
from app.core.rate_limiter import auth_rate_limiter
from app.db.session import get_db
from app.main import app


@pytest.fixture()
def isolated_db_url(tmp_path: Path) -> str:
    db_file = tmp_path / "isolated_test.sqlite3"
    return f"sqlite:///{db_file.as_posix()}"


@pytest.fixture()
def migrated_engine(isolated_db_url: str):
    """Apply the real Alembic migrations to a fresh isolated test database."""
    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", isolated_db_url)

    engine = create_engine(isolated_db_url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_conn, _conn_record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.begin() as conn:
        alembic_cfg.attributes["connection"] = conn
        command.upgrade(alembic_cfg, "head")

    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(migrated_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=migrated_engine,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def dev_settings() -> Settings:
    return Settings(
        ENVIRONMENT="development",
        DATABASE_URL="sqlite:///:memory:",
    )


@pytest.fixture()
def prod_settings() -> Settings:
    return Settings(
        ENVIRONMENT="production",
        DATABASE_URL="sqlite:///:memory:",
    )


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        ENVIRONMENT="test",
        DATABASE_URL="sqlite:///:memory:",
        JWT_SECRET_KEY="test-access-secret-key-at-least-32-chars",
        JWT_REFRESH_SECRET_KEY="test-refresh-secret-key-at-least-32-chars",
        COOKIE_SECURE=False,
    )


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> Generator[None, None, None]:
    auth_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()


@pytest.fixture()
def client(
    db_session: Session,
    test_settings: Settings,
) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_get_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = _override_get_settings
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
