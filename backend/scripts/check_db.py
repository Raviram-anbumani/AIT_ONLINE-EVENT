"""Verify MySQL connectivity using configured backend/.env DATABASE_URL."""

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import engine  # noqa: E402


def main() -> int:
    settings = get_settings()
    print(f"Environment: {settings.ENVIRONMENT}")
    print(f"Target timezone: {settings.TIMEZONE}")
    try:
        with engine.connect() as conn:
            version = conn.execute(text("SELECT VERSION()")).scalar_one()
            current_db = conn.execute(text("SELECT DATABASE()")).scalar_one()
            print(f"MySQL connected successfully! Server: {version}, Schema: {current_db}")
        return 0
    except Exception as exc:
        print(f"MySQL connection check failed ({exc.__class__.__name__}): {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
