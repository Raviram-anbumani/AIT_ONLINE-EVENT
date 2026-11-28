"""
One-time explicit clean data reset & single-admin bootstrap for Decade Dash.
Never imported or executed automatically on application startup.

Usage:
    python -m scripts.reset_clean_production_db --confirm
"""

import argparse
from datetime import date, time
import os
import sys

from sqlalchemy import delete, func, select

from app.core.security import hash_password
from app.db.seed_data import (
    DEFAULT_COMPETITION_DATA,
    DEFAULT_SCORING_DATA,
    DEFAULT_STREAK_MILESTONES,
    DEFAULT_TIME_BONUS_INTERVALS,
)
from app.db.session import SessionLocal
from app.models.achievement import AchievementDefinition, StudentAchievement
from app.models.admin import Admin
from app.models.announcement import Announcement
from app.models.audit_log import AuditLog
from app.models.auth_session import AuthSession
from app.models.challenge import Challenge
from app.models.competition import CompetitionSettings
from app.models.daily_login import DailyLogin
from app.models.leaderboard_snapshot import LeaderboardSnapshot
from app.models.notification import Notification
from app.models.point_adjustment import PointAdjustment
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig
from app.models.streak_milestone import StreakMilestoneAward
from app.models.student import Student
from app.models.student_activity import StudentActivity
from app.models.submission import Submission


def run_clean_reset(admin_email: str, admin_password: str) -> dict[str, int]:
    db = SessionLocal()
    try:
        tables_to_clear = [
            ("auth_sessions", AuthSession),
            ("student_activities", StudentActivity),
            ("notifications", Notification),
            ("point_transactions", PointTransaction),
            ("point_adjustments", PointAdjustment),
            ("streak_milestone_awards", StreakMilestoneAward),
            ("student_achievements", StudentAchievement),
            ("daily_logins", DailyLogin),
            ("leaderboard_snapshots", LeaderboardSnapshot),
            ("submissions", Submission),
            ("challenges", Challenge),
            ("announcements", Announcement),
            ("audit_logs", AuditLog),
            ("students", Student),
            ("admins", Admin),
            ("scoring_configs", ScoringConfig),
        ]

        cleared_counts: dict[str, int] = {}
        for name, model in tables_to_clear:
            count = int(db.scalar(select(func.count()).select_from(model)) or 0)
            db.execute(delete(model))
            cleared_counts[name] = count

        db.flush()

        # Preserve or initialize single CompetitionSettings record
        comp = db.scalar(select(CompetitionSettings).limit(1))
        if comp is None:
            comp = CompetitionSettings(
                id="dec-dash-2026",
                competition_name="Decade Dash",
                tagline="30 Days. 30 Problems. Endless Progress.",
                start_date=date(2026, 12, 1),
                end_date=date(2026, 12, 30),
                conclusion_date=date(2026, 12, 31),
                winner_announcement_period=DEFAULT_COMPETITION_DATA[
                    "winner_announcement_period"
                ],
                timezone="Asia/Kolkata",
                submission_window_start=time(0, 0, 0),
                submission_window_end=time(23, 59, 59),
                registration_enabled=True,
                event_status="active",
                allow_admin_point_adjustments=True,
                leaderboard_frozen=False,
            )
            db.add(comp)
        else:
            comp.competition_name = "Decade Dash"
            comp.tagline = "30 Days. 30 Problems. Endless Progress."
            comp.start_date = date(2026, 12, 1)
            comp.end_date = date(2026, 12, 30)
            comp.conclusion_date = date(2026, 12, 31)
            comp.timezone = "Asia/Kolkata"
            comp.submission_window_start = time(0, 0, 0)
            comp.submission_window_end = time(23, 59, 59)
            comp.registration_enabled = True
            comp.event_status = "active"
            comp.allow_admin_point_adjustments = True
            comp.leaderboard_frozen = False

        # Initialize official ScoringConfig v1 (no invented completion bonus)
        scoring_v1 = ScoringConfig(
            version=1,
            easy_points=DEFAULT_SCORING_DATA["easy_points"],
            medium_points=DEFAULT_SCORING_DATA["medium_points"],
            hard_points=DEFAULT_SCORING_DATA["hard_points"],
            login_points=DEFAULT_SCORING_DATA["login_points"],
            completion_bonus=0,
            completion_bonus_enabled=False,
            streak_milestones_json=list(DEFAULT_STREAK_MILESTONES),
            time_bonus_intervals_json=list(DEFAULT_TIME_BONUS_INTERVALS),
            is_active=True,
            active_slot=1,
        )
        db.add(scoring_v1)

        # Create the single administrator account
        single_admin = Admin(
            id="adm-ait-svce-01",
            name="AIT Administrator",
            email=admin_email.strip().lower(),
            password_hash=hash_password(admin_password),
            role="super_admin",
            title="Event Administrator",
            department="AIT",
            avatar_color="#5741C8",
            is_active=True,
        )
        db.add(single_admin)

        db.commit()
        return cleared_counts
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean reset Decade Dash database.")
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirm transactional reset of all user and competition records.",
    )
    args = parser.parse_args()
    if not args.confirm:
        print("Aborted: pass --confirm to execute clean data reset.", file=sys.stderr)
        return 1

    admin_email = os.environ.get("DECDASH_ADMIN_EMAIL", "adminofait@svce.ac.in")
    admin_password = os.environ.get("DECDASH_ADMIN_PASSWORD", "ait2026")

    cleared = run_clean_reset(admin_email=admin_email, admin_password=admin_password)
    print("Clean reset completed. Cleared row counts:")
    for tbl, cnt in cleared.items():
        print(f"  {tbl}: {cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
