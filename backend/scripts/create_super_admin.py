"""Controlled CLI to create or promote an initial Super Admin without hardcoded credentials."""

import argparse
import getpass
import os
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import Admin  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an initial Super Admin account.")
    parser.add_argument("--name", required=True, help="Administrator full name")
    parser.add_argument("--email", required=True, help="Administrator email address")
    parser.add_argument("--title", default="Lead Event Organizer", help="Role title")
    parser.add_argument("--department", default="Information Technology", help="Department")
    args = parser.parse_args()

    email_normalized = args.email.strip().lower()
    password = os.getenv("SUPER_ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Enter Super Admin password (min 10 chars): ")
        confirm = getpass.getpass("Confirm Super Admin password: ")
        if password != confirm:
            print("Error: passwords do not match.")
            return 1

    if len(password) < 10:
        print("Error: Super Admin password must be at least 10 characters.")
        return 1

    with SessionLocal() as db:
        existing = db.scalar(select(Admin).where(Admin.email == email_normalized))
        if existing is not None:
            print(f"Admin account with email {email_normalized} already exists (id={existing.id}).")
            return 0

        admin = Admin(
            name=args.name.strip(),
            email=email_normalized,
            password_hash=hash_password(password),
            role="super_admin",
            title=args.title.strip(),
            department=args.department.strip(),
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"Created Super Admin account: {admin.email} (id={admin.id})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
