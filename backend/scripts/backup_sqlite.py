"""Online, WAL-safe SQLite backup & integrity verification utility for Dec&Dash.

Uses Python's built-in `sqlite3.Connection.backup()` API so backups are crash-consistent
even while the FastAPI server is serving concurrent reads and writes in WAL mode.

Usage (from `backend/`):
    python scripts/backup_sqlite.py
    python scripts/backup_sqlite.py --dest-dir /data/backups --keep 14
    python scripts/backup_sqlite.py --source /data/decanddash.db --dest-dir /data/backups
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy.engine import make_url

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.db.session import _resolve_sqlite_url  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")


def resolve_source_path(source_arg: str | None) -> Path:
    if source_arg:
        p = Path(source_arg)
        if p.is_absolute():
            return p
        if p.exists():
            return p.resolve()
        return (BACKEND_ROOT / p).resolve()

    resolved_url = _resolve_sqlite_url(get_settings().DATABASE_URL)
    url = make_url(resolved_url)
    if not url.drivername.startswith("sqlite") or not url.database or url.database == ":memory:":
        raise RuntimeError(
            "Active DATABASE_URL is not a file-based SQLite database. Pass --source explicitly."
        )
    return Path(url.database).resolve()


def create_verified_backup(
    *,
    source_path: Path,
    dest_dir: Path,
    keep: int | None = None,
) -> Path:
    if not source_path.exists():
        raise FileNotFoundError(f"Source SQLite database not found: {source_path}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(IST).strftime("%Y%m%d_%H%M%S_IST")
    backup_path = dest_dir / f"{source_path.stem}_backup_{ts}.db"

    src_conn = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True, timeout=30)
    dst_conn = sqlite3.connect(str(backup_path), timeout=30)
    try:
        src_conn.execute("PRAGMA busy_timeout=30000;")
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()

    # Verify backup readability and structural integrity before trusting it.
    verify_conn = sqlite3.connect(f"file:{backup_path.as_posix()}?mode=ro", uri=True)
    try:
        result = verify_conn.execute("PRAGMA integrity_check;").fetchone()
        if not result or result[0] != "ok":
            raise RuntimeError(f"Backup integrity check failed: {result}")
    finally:
        verify_conn.close()

    if keep is not None and keep >= 1:
        pattern = f"{source_path.stem}_backup_*.db"
        existing = sorted(dest_dir.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
        for old_file in existing[keep:]:
            old_file.unlink(missing_ok=True)

    return backup_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a WAL-safe verified SQLite backup.")
    parser.add_argument("--source", type=str, default=None, help="Source SQLite DB file path.")
    parser.add_argument(
        "--dest-dir",
        type=str,
        default=str(BACKEND_ROOT / "backups"),
        help="Directory to write backup snapshots into.",
    )
    parser.add_argument(
        "--keep",
        type=int,
        default=None,
        help="Optional number of most-recent backups to retain in --dest-dir.",
    )
    args = parser.parse_args()

    source_path = resolve_source_path(args.source)
    dest_dir = Path(args.dest_dir)
    if not dest_dir.is_absolute():
        dest_dir = (BACKEND_ROOT / dest_dir).resolve()

    backup_path = create_verified_backup(
        source_path=source_path,
        dest_dir=dest_dir,
        keep=args.keep,
    )
    size_bytes = backup_path.stat().st_size
    print(f"BACKUP_OK path={backup_path} bytes={size_bytes} integrity=ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
