from datetime import datetime
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import delete, func, inspect, or_, select, update
from sqlalchemy.orm import Session

from app.core.rbac import AdminRole
from app.core.time_ist import ensure_utc, to_competition_tz
from app.models.achievement import AchievementDefinition, StudentAchievement
from app.models.admin import Admin
from app.models.announcement import Announcement
from app.models.audit_log import AuditLog
from app.models.auth_session import AuthSession
from app.models.challenge import Challenge
from app.models.coding_session import CodingSession, CodingSessionEvent
from app.models.competition import CompetitionSettings
from app.models.daily_login import DailyLogin
from app.models.excel_import_batch import ExcelImportBatch
from app.models.leaderboard_snapshot import LeaderboardSnapshot
from app.models.notification import Notification
from app.models.point_adjustment import PointAdjustment
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig
from app.models.streak_milestone import StreakMilestoneAward
from app.models.student import Student
from app.models.student_activity import StudentActivity
from app.models.submission import Submission
from app.schemas.admin_management import AdminDatabaseCleanupResult
from app.services.competition_service import load_competition_settings_or_404

CONFIRM_CLEAR_SUBMISSIONS = "CLEAR SUBMISSIONS"
CONFIRM_DELETE_ALL_STUDENT_DATA = "DELETE ALL STUDENT DATA"
CONFIRM_RESET_ALL_EVENT_DATA = "RESET FOR TESTING"

REQUIRED_TABLES: tuple[str, ...] = (
    "admins",
    "students",
    "auth_sessions",
    "competition_settings",
    "scoring_configs",
    "challenges",
    "achievement_definitions",
    "submissions",
    "coding_sessions",
    "coding_session_events",
    "daily_logins",
    "streak_milestone_awards",
    "point_transactions",
    "point_adjustments",
    "student_achievements",
    "announcements",
    "notifications",
    "student_activities",
    "leaderboard_snapshots",
    "audit_logs",
    "excel_import_batches",
)

CleanupOperation = Literal[
    "submissions_and_communications",
    "all_student_data",
    "reset_all_event_data",
]


def _role_label(role: str) -> str:
    return "Super Admin" if role == AdminRole.SUPER_ADMIN.value else "Club Admin"


def _verify_database_preconditions(db: Session) -> None:
    """Ensure the bound engine targets the active configured database and all expected tables exist."""
    bind = db.get_bind()
    if bind is None:
        raise RuntimeError("Database session has no active engine binding.")
    existing_tables = set(inspect(bind).get_table_names())
    missing = [tbl for tbl in REQUIRED_TABLES if tbl not in existing_tables]
    if missing:
        raise RuntimeError(
            f"Database safety check failed; missing expected tables: {', '.join(missing)}"
        )


def _snapshot_preserved_counts(db: Session) -> dict[str, int]:
    return {
        "admins": int(db.scalar(select(func.count(Admin.id))) or 0),
        "admin_auth_sessions": int(
            db.scalar(
                select(func.count(AuthSession.id)).where(AuthSession.account_type == "admin")
            )
            or 0
        ),
        "challenges": int(db.scalar(select(func.count(Challenge.id))) or 0),
        "competition_settings": int(
            db.scalar(select(func.count(CompetitionSettings.id))) or 0
        ),
        "scoring_configs": int(db.scalar(select(func.count(ScoringConfig.id))) or 0),
        "achievement_definitions": int(
            db.scalar(select(func.count(AchievementDefinition.id))) or 0
        ),
        "students": int(db.scalar(select(func.count(Student.id))) or 0),
        "daily_logins": int(db.scalar(select(func.count(DailyLogin.id))) or 0),
        "point_adjustments": int(db.scalar(select(func.count(PointAdjustment.id))) or 0),
        "audit_logs": int(db.scalar(select(func.count(AuditLog.id))) or 0),
    }


def _record_failed_cleanup_audit(
    *,
    bind,
    admin: Admin,
    operation: CleanupOperation,
    error_class: str,
) -> None:
    """Persist an isolated failure audit record after rollback without exposing SQL details."""
    audit_db = Session(bind=bind)
    try:
        action = {
            "submissions_and_communications": "CLEANUP_SUBMISSIONS_FAILED",
            "all_student_data": "CLEANUP_ALL_STUDENTS_FAILED",
            "reset_all_event_data": "RESET_ALL_EVENT_DATA_FAILED",
        }[operation]
        label = {
            "submissions_and_communications": "Clear Submissions & Communications",
            "all_student_data": "Clear All Student Data",
            "reset_all_event_data": "Reset All Event Data",
        }[operation]
        audit_db.add(
            AuditLog(
                admin_id=admin.id,
                admin_name=admin.name,
                admin_role=_role_label(admin.role),
                action=action,
                module="Event Settings",
                affected_record=f"Database Cleanup ({label})",
                description=(
                    f"{admin.name} attempted {label}, but the operation failed ({error_class}) "
                    "and all database changes were rolled back atomically."
                ),
                reason="FAILED — transaction rolled back atomically",
            )
        )
        audit_db.commit()
    except Exception:
        audit_db.rollback()
    finally:
        audit_db.close()


def _validate_confirmation_phrase(provided: str, expected: str) -> None:
    if provided != expected:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid confirmation phrase. Type '{expected}' exactly to proceed.",
        )


def clear_submissions_and_communications(
    db: Session,
    *,
    admin: Admin,
    confirmation_phrase: str,
    now_utc: datetime,
) -> AdminDatabaseCleanupResult:
    """
    Option 1: Clear all submissions, announcements, and submission/communication notifications.

    FK & Consistency Policy:
    - `point_transactions.related_submission_id` has FK `ON DELETE RESTRICT` referencing `submissions.id`.
    - Deleting submission-linked transactions (`related_submission_id IS NOT NULL`), streak milestone
      awards & `streak_bonus` / `completion_bonus` ledger rows, submission-earned `student_achievements`,
      and `accepted`/`rejected` `student_activities` prevents FK failures, orphaned references, and
      misleading scores while strictly preserving student accounts, `daily_logins`, `daily_login`
      transactions, standalone `point_adjustments`, and all admin/challenge/config/definition records.
    """
    _validate_confirmation_phrase(confirmation_phrase, CONFIRM_CLEAR_SUBMISSIONS)

    authoritative_utc = ensure_utc(now_utc)
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"
    bind = db.get_bind()

    try:
        _verify_database_preconditions(db)
        pre_preserved = _snapshot_preserved_counts(db)

        notif_filter = or_(
            Notification.announcement_id.is_not(None),
            Notification.type.in_(("announcement", "accepted", "rejected", "submission")),
        )
        deleted_notifications = int(
            db.execute(delete(Notification).where(notif_filter)).rowcount or 0
        )
        deleted_announcements = int(db.execute(delete(Announcement)).rowcount or 0)

        adjusted_tx_ids = select(PointAdjustment.point_transaction_id)
        sub_derived_tx_filter = or_(
            PointTransaction.related_submission_id.is_not(None),
            PointTransaction.transaction_type.in_(("streak_bonus", "completion_bonus")),
        )
        deleted_point_tx = int(
            db.execute(
                delete(PointTransaction).where(
                    sub_derived_tx_filter,
                    ~PointTransaction.id.in_(adjusted_tx_ids),
                )
            ).rowcount
            or 0
        )

        deleted_streaks = int(db.execute(delete(StreakMilestoneAward)).rowcount or 0)
        deleted_achievements = int(db.execute(delete(StudentAchievement)).rowcount or 0)
        deleted_activities = int(
            db.execute(
                delete(StudentActivity).where(
                    StudentActivity.type.in_(("accepted", "rejected"))
                )
            ).rowcount
            or 0
        )
        deleted_session_events = int(db.execute(delete(CodingSessionEvent)).rowcount or 0)
        deleted_submissions = int(db.execute(delete(Submission)).rowcount or 0)
        deleted_coding_sessions = int(db.execute(delete(CodingSession)).rowcount or 0)

        db.flush()

        # Post-deletion safety verification before committing
        remaining_submissions = int(db.scalar(select(func.count(Submission.id))) or 0)
        remaining_coding_sessions = int(db.scalar(select(func.count(CodingSession.id))) or 0)
        remaining_session_events = int(
            db.scalar(select(func.count(CodingSessionEvent.id))) or 0
        )
        remaining_announcements = int(db.scalar(select(func.count(Announcement.id))) or 0)
        remaining_sub_notifs = int(
            db.scalar(select(func.count(Notification.id)).where(notif_filter)) or 0
        )
        post_preserved = _snapshot_preserved_counts(db)

        if (
            remaining_submissions != 0
            or remaining_coding_sessions != 0
            or remaining_session_events != 0
            or remaining_announcements != 0
            or remaining_sub_notifs != 0
        ):
            raise RuntimeError("Post-cleanup zero-count invariant check failed.")

        for key in (
            "admins",
            "admin_auth_sessions",
            "challenges",
            "competition_settings",
            "scoring_configs",
            "achievement_definitions",
            "students",
            "daily_logins",
            "point_adjustments",
        ):
            if post_preserved[key] != pre_preserved[key]:
                raise RuntimeError(f"Preserved entity count changed unexpectedly for '{key}'.")

        deleted_counts = {
            "submissions": deleted_submissions,
            "coding_sessions": deleted_coding_sessions,
            "coding_session_events": deleted_session_events,
            "announcements": deleted_announcements,
            "messages": 0,
            "notifications": deleted_notifications,
            "point_transactions_submission_derived": deleted_point_tx,
            "streak_milestone_awards": deleted_streaks,
            "student_achievements": deleted_achievements,
            "student_activities_submission_derived": deleted_activities,
        }
        total_deleted = sum(deleted_counts.values())

        summary_pairs = ", ".join(f"{k}={v}" for k, v in deleted_counts.items())
        audit_entry = AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="CLEANUP_SUBMISSIONS_COMMUNICATIONS",
            module="Event Settings",
            affected_record="Submissions & Communications",
            description=(
                f"{admin.name} cleared submissions & communications "
                f"(status=COMPLETED, total_deleted={total_deleted}: {summary_pairs})."
            ),
            reason=f"Confirmed with '{CONFIRM_CLEAR_SUBMISSIONS}'",
            created_at=authoritative_utc,
        )
        db.add(audit_entry)
        db.flush()
        audit_log_id = audit_entry.id
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        _record_failed_cleanup_audit(
            bind=bind,
            admin=admin,
            operation="submissions_and_communications",
            error_class=exc.__class__.__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to clear submissions and communications. All changes were rolled back.",
        ) from exc

    post_preserved["audit_logs"] = int(db.scalar(select(func.count(AuditLog.id))) or 0)
    return AdminDatabaseCleanupResult(
        operation="submissions_and_communications",
        status="completed",
        executed_at_utc=authoritative_utc,
        executed_at_ist=to_competition_tz(authoritative_utc, tz_name),
        admin_id=admin.id,
        admin_name=admin.name,
        audit_log_id=audit_log_id,
        total_deleted=total_deleted,
        deleted_counts=deleted_counts,
        preserved_counts=post_preserved,
        post_cleanup_verified=True,
        policy_notes=[
            "No separate messages table exists in the schema (messages deleted: 0).",
            "Submission-linked point transactions (difficulty, time bonus, recalculation), streak milestone awards, and submission-derived achievements/activities were removed to satisfy RESTRICT foreign keys and avoid misleading scores.",
            "Student accounts, student sessions, daily logins, daily login point transactions, and standalone manual point adjustments were preserved.",
        ],
    )


def clear_all_student_data(
    db: Session,
    *,
    admin: Admin,
    confirmation_phrase: str,
    now_utc: datetime,
) -> AdminDatabaseCleanupResult:
    """
    Option 2: Clear all student accounts and every student-owned competition record,
    plus announcements, while strictly preserving admins, admin sessions, challenges,
    competition settings, scoring configs, achievement definitions, and audit logs.
    """
    _validate_confirmation_phrase(confirmation_phrase, CONFIRM_DELETE_ALL_STUDENT_DATA)

    authoritative_utc = ensure_utc(now_utc)
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"
    bind = db.get_bind()

    try:
        _verify_database_preconditions(db)
        pre_preserved = _snapshot_preserved_counts(db)

        # Clear parent_session_id self-references on student sessions before deletion
        db.execute(
            update(AuthSession)
            .where(AuthSession.account_type == "student")
            .values(parent_session_id=None)
        )
        deleted_student_sessions = int(
            db.execute(
                delete(AuthSession).where(AuthSession.account_type == "student")
            ).rowcount
            or 0
        )

        # Communications (notifications before announcements so announcement_id never orphans)
        deleted_notifications = int(db.execute(delete(Notification)).rowcount or 0)
        deleted_announcements = int(db.execute(delete(Announcement)).rowcount or 0)

        # Student-owned activity, badges & leaderboard snapshots
        deleted_activities = int(db.execute(delete(StudentActivity)).rowcount or 0)
        deleted_achievements = int(db.execute(delete(StudentAchievement)).rowcount or 0)
        deleted_snapshots = int(db.execute(delete(LeaderboardSnapshot)).rowcount or 0)

        # Scoring & submissions in FK-safe order:
        # point_adjustments -> point_transactions -> streak_milestone_awards & daily_logins -> submissions -> students
        deleted_adjustments = int(db.execute(delete(PointAdjustment)).rowcount or 0)
        deleted_point_tx = int(db.execute(delete(PointTransaction)).rowcount or 0)
        deleted_streaks = int(db.execute(delete(StreakMilestoneAward)).rowcount or 0)
        deleted_logins = int(db.execute(delete(DailyLogin)).rowcount or 0)
        deleted_session_events = int(db.execute(delete(CodingSessionEvent)).rowcount or 0)
        deleted_submissions = int(db.execute(delete(Submission)).rowcount or 0)
        deleted_coding_sessions = int(db.execute(delete(CodingSession)).rowcount or 0)
        deleted_students = int(db.execute(delete(Student)).rowcount or 0)

        db.flush()

        # Post-deletion zero verification across all student & communication tables
        zero_checks = {
            "students": int(db.scalar(select(func.count(Student.id))) or 0),
            "student_auth_sessions": int(
                db.scalar(
                    select(func.count(AuthSession.id)).where(
                        AuthSession.account_type == "student"
                    )
                )
                or 0
            ),
            "submissions": int(db.scalar(select(func.count(Submission.id))) or 0),
            "coding_sessions": int(db.scalar(select(func.count(CodingSession.id))) or 0),
            "coding_session_events": int(
                db.scalar(select(func.count(CodingSessionEvent.id))) or 0
            ),
            "point_transactions": int(
                db.scalar(select(func.count(PointTransaction.id))) or 0
            ),
            "point_adjustments": int(
                db.scalar(select(func.count(PointAdjustment.id))) or 0
            ),
            "daily_logins": int(db.scalar(select(func.count(DailyLogin.id))) or 0),
            "streak_milestone_awards": int(
                db.scalar(select(func.count(StreakMilestoneAward.id))) or 0
            ),
            "student_achievements": int(
                db.scalar(select(func.count(StudentAchievement.id))) or 0
            ),
            "notifications": int(db.scalar(select(func.count(Notification.id))) or 0),
            "student_activities": int(
                db.scalar(select(func.count(StudentActivity.id))) or 0
            ),
            "leaderboard_snapshots": int(
                db.scalar(select(func.count(LeaderboardSnapshot.id))) or 0
            ),
            "announcements": int(db.scalar(select(func.count(Announcement.id))) or 0),
        }
        non_zero = [k for k, v in zero_checks.items() if v != 0]
        if non_zero:
            raise RuntimeError(
                f"Post-cleanup zero check failed for: {', '.join(non_zero)}"
            )

        post_preserved = _snapshot_preserved_counts(db)
        for key in (
            "admins",
            "admin_auth_sessions",
            "challenges",
            "competition_settings",
            "scoring_configs",
            "achievement_definitions",
        ):
            if post_preserved[key] != pre_preserved[key]:
                raise RuntimeError(f"Preserved entity count changed unexpectedly for '{key}'.")

        deleted_counts = {
            "students": deleted_students,
            "student_auth_sessions": deleted_student_sessions,
            "submissions": deleted_submissions,
            "coding_sessions": deleted_coding_sessions,
            "coding_session_events": deleted_session_events,
            "point_transactions": deleted_point_tx,
            "point_adjustments": deleted_adjustments,
            "daily_logins": deleted_logins,
            "streak_milestone_awards": deleted_streaks,
            "student_achievements": deleted_achievements,
            "notifications": deleted_notifications,
            "student_activities": deleted_activities,
            "leaderboard_snapshots": deleted_snapshots,
            "announcements": deleted_announcements,
            "messages": 0,
        }
        total_deleted = sum(deleted_counts.values())

        summary_pairs = ", ".join(f"{k}={v}" for k, v in deleted_counts.items())
        audit_entry = AuditLog(
            admin_id=admin.id,
            admin_name=admin.name,
            admin_role=_role_label(admin.role),
            action="CLEANUP_ALL_STUDENT_DATA",
            module="Event Settings",
            affected_record="All Student & Communication Data",
            description=(
                f"{admin.name} cleared all student accounts, submissions, scores, "
                f"activity, and announcements (status=COMPLETED, total_deleted={total_deleted}: "
                f"{summary_pairs})."
            ),
            reason=f"Confirmed with '{CONFIRM_DELETE_ALL_STUDENT_DATA}'",
            created_at=authoritative_utc,
        )
        db.add(audit_entry)
        db.flush()
        audit_log_id = audit_entry.id
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        _record_failed_cleanup_audit(
            bind=bind,
            admin=admin,
            operation="all_student_data",
            error_class=exc.__class__.__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to clear student data. All changes were rolled back.",
        ) from exc

    post_preserved["audit_logs"] = int(db.scalar(select(func.count(AuditLog.id))) or 0)
    return AdminDatabaseCleanupResult(
        operation="all_student_data",
        status="completed",
        executed_at_utc=authoritative_utc,
        executed_at_ist=to_competition_tz(authoritative_utc, tz_name),
        admin_id=admin.id,
        admin_name=admin.name,
        audit_log_id=audit_log_id,
        total_deleted=total_deleted,
        deleted_counts=deleted_counts,
        preserved_counts=post_preserved,
        post_cleanup_verified=True,
        policy_notes=[
            "No separate messages table exists in the schema (messages deleted: 0).",
            "Administrator account, admin authentication sessions, challenges/problems, competition settings, scoring configs, achievement definitions, and historical audit logs were preserved.",
        ],
    )


def reset_all_event_data(
    db: Session,
    *,
    admin: Admin,
    confirmation_phrase: str,
    now_utc: datetime,
) -> AdminDatabaseCleanupResult:
    """
    Option 3: Reset all event/testing data for a fresh test run inside a single atomic transaction.

    Deletes all student accounts & sessions, uploaded challenges/problems & Excel import batches,
    submissions, coding sessions/events, scoring transactions/adjustments/logins/streaks/snapshots,
    unlocked achievements, notifications, activities, announcements, and historical audit logs.

    Strictly preserves: admins, admin auth sessions, competition_settings, scoring_configs,
    achievement_definitions, and alembic_version. Does NOT write a new audit log entry on success
    so that audit_logs stays completely empty.
    """
    _validate_confirmation_phrase(confirmation_phrase, CONFIRM_RESET_ALL_EVENT_DATA)

    authoritative_utc = ensure_utc(now_utc)
    comp_settings = load_competition_settings_or_404(db)
    tz_name = comp_settings.timezone or "Asia/Kolkata"
    bind = db.get_bind()

    try:
        _verify_database_preconditions(db)
        pre_preserved = _snapshot_preserved_counts(db)

        # Clear self-referencing parent_session_id on student sessions before deletion
        db.execute(
            update(AuthSession)
            .where(AuthSession.account_type == "student")
            .values(parent_session_id=None)
        )
        deleted_student_sessions = int(
            db.execute(
                delete(AuthSession).where(AuthSession.account_type == "student")
            ).rowcount
            or 0
        )

        # Communications (notifications before announcements to satisfy FK)
        deleted_notifications = int(db.execute(delete(Notification)).rowcount or 0)
        deleted_announcements = int(db.execute(delete(Announcement)).rowcount or 0)

        # Student-owned activity, badges & leaderboard snapshots
        deleted_activities = int(db.execute(delete(StudentActivity)).rowcount or 0)
        deleted_achievements = int(db.execute(delete(StudentAchievement)).rowcount or 0)
        deleted_snapshots = int(db.execute(delete(LeaderboardSnapshot)).rowcount or 0)

        # Scoring, submissions, arena sessions & student accounts in FK-safe order
        deleted_adjustments = int(db.execute(delete(PointAdjustment)).rowcount or 0)
        deleted_point_tx = int(db.execute(delete(PointTransaction)).rowcount or 0)
        deleted_streaks = int(db.execute(delete(StreakMilestoneAward)).rowcount or 0)
        deleted_logins = int(db.execute(delete(DailyLogin)).rowcount or 0)
        deleted_session_events = int(db.execute(delete(CodingSessionEvent)).rowcount or 0)
        deleted_submissions = int(db.execute(delete(Submission)).rowcount or 0)
        deleted_coding_sessions = int(db.execute(delete(CodingSession)).rowcount or 0)
        deleted_students = int(db.execute(delete(Student)).rowcount or 0)

        # Problems / challenges & Excel import records
        deleted_import_batches = int(db.execute(delete(ExcelImportBatch)).rowcount or 0)
        deleted_challenges = int(db.execute(delete(Challenge)).rowcount or 0)

        # Wipe all historical audit logs (and do NOT add a new audit entry on success)
        deleted_audit_logs = int(db.execute(delete(AuditLog)).rowcount or 0)

        db.flush()

        # Post-deletion zero check across every wiped table
        zero_checks = {
            "students": int(db.scalar(select(func.count(Student.id))) or 0),
            "student_auth_sessions": int(
                db.scalar(
                    select(func.count(AuthSession.id)).where(
                        AuthSession.account_type == "student"
                    )
                )
                or 0
            ),
            "submissions": int(db.scalar(select(func.count(Submission.id))) or 0),
            "coding_sessions": int(db.scalar(select(func.count(CodingSession.id))) or 0),
            "coding_session_events": int(
                db.scalar(select(func.count(CodingSessionEvent.id))) or 0
            ),
            "point_transactions": int(
                db.scalar(select(func.count(PointTransaction.id))) or 0
            ),
            "point_adjustments": int(
                db.scalar(select(func.count(PointAdjustment.id))) or 0
            ),
            "daily_logins": int(db.scalar(select(func.count(DailyLogin.id))) or 0),
            "streak_milestone_awards": int(
                db.scalar(select(func.count(StreakMilestoneAward.id))) or 0
            ),
            "student_achievements": int(
                db.scalar(select(func.count(StudentAchievement.id))) or 0
            ),
            "notifications": int(db.scalar(select(func.count(Notification.id))) or 0),
            "student_activities": int(
                db.scalar(select(func.count(StudentActivity.id))) or 0
            ),
            "leaderboard_snapshots": int(
                db.scalar(select(func.count(LeaderboardSnapshot.id))) or 0
            ),
            "announcements": int(db.scalar(select(func.count(Announcement.id))) or 0),
            "excel_import_batches": int(
                db.scalar(select(func.count(ExcelImportBatch.id))) or 0
            ),
            "challenges": int(db.scalar(select(func.count(Challenge.id))) or 0),
            "audit_logs": int(db.scalar(select(func.count(AuditLog.id))) or 0),
        }
        non_zero = [k for k, v in zero_checks.items() if v != 0]
        if non_zero:
            raise RuntimeError(
                f"Post-reset zero check failed for: {', '.join(non_zero)}"
            )

        post_preserved = _snapshot_preserved_counts(db)
        for key in (
            "admins",
            "admin_auth_sessions",
            "competition_settings",
            "scoring_configs",
            "achievement_definitions",
        ):
            if post_preserved[key] != pre_preserved[key]:
                raise RuntimeError(f"Preserved entity count changed unexpectedly for '{key}'.")

        deleted_counts = {
            "students": deleted_students,
            "student_auth_sessions": deleted_student_sessions,
            "challenges": deleted_challenges,
            "excel_import_batches": deleted_import_batches,
            "submissions": deleted_submissions,
            "coding_sessions": deleted_coding_sessions,
            "coding_session_events": deleted_session_events,
            "point_transactions": deleted_point_tx,
            "point_adjustments": deleted_adjustments,
            "daily_logins": deleted_logins,
            "streak_milestone_awards": deleted_streaks,
            "student_achievements": deleted_achievements,
            "notifications": deleted_notifications,
            "student_activities": deleted_activities,
            "leaderboard_snapshots": deleted_snapshots,
            "announcements": deleted_announcements,
            "audit_logs": deleted_audit_logs,
            "messages": 0,
        }
        total_deleted = sum(deleted_counts.values())
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        _record_failed_cleanup_audit(
            bind=bind,
            admin=admin,
            operation="reset_all_event_data",
            error_class=exc.__class__.__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reset event data. All changes were rolled back.",
        ) from exc

    return AdminDatabaseCleanupResult(
        operation="reset_all_event_data",
        status="completed",
        executed_at_utc=authoritative_utc,
        executed_at_ist=to_competition_tz(authoritative_utc, tz_name),
        admin_id=admin.id,
        admin_name=admin.name,
        audit_log_id=None,
        total_deleted=total_deleted,
        deleted_counts=deleted_counts,
        preserved_counts=post_preserved,
        post_cleanup_verified=True,
        policy_notes=[
            "No separate messages table exists in the schema (messages deleted: 0).",
            "No audit log entry was written for this reset so that Audit Logs remains completely empty.",
            "Administrator account, active admin session, event settings & dates, scoring configurations & version history, achievement badge definitions, and Alembic migrations were preserved.",
        ],
    )
