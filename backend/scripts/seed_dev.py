"""Run idempotent development seeding (blocked when ENVIRONMENT=production)."""

import argparse
import os
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.db.seed import seed_development_data  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Dec&Dash development database.")
    parser.add_argument(
        "--demo-student-password",
        default=os.getenv("DEV_STUDENT_PASSWORD"),
        help="Optional password for demo student account (defaults to DEV_STUDENT_PASSWORD env var or random token).",
    )
    parser.add_argument(
        "--no-demo-activity",
        action="store_true",
        help="Seed settings, scoring, challenges, and student accounts without historical demo submissions.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if settings.is_production:
        print("Refusing to run development seed when ENVIRONMENT=production.")
        return 1

    with SessionLocal() as db:
        inserted = seed_development_data(
            db,
            settings=settings,
            demo_student_password=args.demo_student_password,
            include_demo_activity=not args.no_demo_activity,
        )

    print("Development seed completed idempotently:")
    for key, count in inserted.items():
        print(f"  {key}: +{count} inserted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
