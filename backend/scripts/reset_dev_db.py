"""Guarded CLI utility to reset development database data and optionally re-seed."""

import argparse
import os
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.db.seed import reset_development_data, seed_development_data  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Reset all Dec&Dash tables in development environment."
    )
    parser.add_argument(
        "--yes-i-know-this-deletes-dev-data",
        action="store_true",
        required=True,
        help="Explicit safeguard confirmation flag.",
    )
    parser.add_argument(
        "--reseed",
        action="store_true",
        help="Re-run idempotent development seed after clearing.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if settings.is_production:
        print("ABORTED: Refusing to reset database when ENVIRONMENT=production.")
        return 1

    with SessionLocal() as db:
        reset_development_data(db, settings=settings, confirm_reset=args.yes_i_know_this_deletes_dev_data)
        print("Development database tables cleared.")
        if args.reseed:
            inserted = seed_development_data(
                db,
                settings=settings,
                demo_student_password=os.getenv("DEV_STUDENT_PASSWORD"),
            )
            print(f"Re-seeded development dataset: {inserted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
