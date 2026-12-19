"""Tests for Safe Database Cleanup / Truncate Details operations."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app.services.admin_cleanup_service as cleanup_svc
from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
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
from tests.test_admin_management import _setup_admins, _setup_student
from tests.test_student_competition import freeze_clock


def _seed_full_competition_dataset(
    client: TestClient,
    db_session: Session,
) -> dict:
    """Populate realistic students, challenges, submissions, scores, adjustments, announcements, and notifications."""
    seed_core_reference_data(db_session)

    # Add a second scoring config version (inactive) to verify all versions are preserved
    cfg_v1 = db_session.scalar(select(ScoringConfig).where(ScoringConfig.version == 1))
    assert cfg_v1 is not None
    cfg_v2 = ScoringConfig(
        version=2,
        easy_points=15,
        medium_points=25,
        hard_points=40,
        login_points=3,
        completion_bonus=60,
        completion_bonus_enabled=True,
        streak_milestones_json=list(cfg_v1.streak_milestones_json),
        time_bonus_intervals_json=list(cfg_v1.time_bonus_intervals_json),
        is_active=False,
        active_slot=None,
    )
    db_session.add(cfg_v2)
    db_session.commit()

    admins = _setup_admins(client, db_session)
    super_admin, super_tok = admins["super"]
    club_admin, club_tok = admins["club"]

    stu1, stu1_tok = _setup_student(
        client,
        db_session,
        student_id="stu-clean-1",
        name="Asha Nair",
        email="asha@svce.ac.in",
        reg_no="2023CSE001",
        lc_user="asha_lc",
    )
    stu2, stu2_tok = _setup_student(
        client,
        db_session,
        student_id="stu-clean-2",
        name="Bala Kumar",
        email="bala@svce.ac.in",
        reg_no="2023CSE002",
        lc_user="bala_lc",
    )

    # Simulate Day 1 active clock & perform a refresh so parent_session_id self-FK exists on student AuthSession
    day1_utc = datetime(2026, 12, 1, 9, 0, tzinfo=IST).astimezone(timezone.utc)
    with freeze_clock(day1_utc):
        refresh_login = client.post(
            "/api/v1/auth/student/login",
            json={"email": stu1.email, "password": "ValidPass123!"},
        ).json()["data"]["tokens"]["refresh_token"]
        client.post("/api/v1/auth/student/refresh", json={"refresh_token": refresh_login})

        # Record daily login for stu1 (+2 pts)
        dl_res = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {stu1_tok}"},
        )
        assert dl_res.status_code == 200

        # Student 1 & Student 2 submit Day 1 and get reviewed (1 accepted, 1 rejected)
        ch1 = db_session.scalar(select(Challenge).where(Challenge.day_number == 1))
        ch2 = db_session.scalar(select(Challenge).where(Challenge.day_number == 2))
        assert ch1 is not None and ch2 is not None

        s1_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu1_tok}"},
            json={
                "challenge_id": ch1.id,
                "submission_url": f"https://leetcode.com/problems/{ch1.slug}/submissions/910001/",
            },
        )
        assert s1_res.status_code == 201
        sub1_id = s1_res.json()["data"]["id"]

        acc_res = client.post(
            f"/api/v1/admin/submissions/{sub1_id}/accept",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"reviewer_note": "Clean pass"},
        )
        assert acc_res.status_code == 200

        s2_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu2_tok}"},
            json={
                "challenge_id": ch1.id,
                "submission_url": f"https://leetcode.com/problems/{ch1.slug}/submissions/910002/",
            },
        )
        assert s2_res.status_code == 201
        sub2_id = s2_res.json()["data"]["id"]

        rej_res = client.post(
            f"/api/v1/admin/submissions/{sub2_id}/reject",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"rejection_reason": "Wrong submission link"},
        )
        assert rej_res.status_code == 200

    # Manual point adjustment for stu1 (+10 bonus points, preserved in Option 1, removed in Option 2)
    adj_res = client.post(
        "/api/v1/admin/point-adjustments",
        headers={"Authorization": f"Bearer {super_tok}"},
        json={
            "student_id": stu1.id,
            "amount": 10,
            "reason": "Volunteer help",
        },
    )
    assert adj_res.status_code == 201

    # Add a streak milestone award + ledger transaction + leaderboard snapshot + system notification + announcements
    streak_award = StreakMilestoneAward(
        student_id=stu1.id,
        milestone_days=3,
        awarded_points=5,
        scoring_config_version=1,
        awarded_at=day1_utc,
        is_demo=False,
    )
    db_session.add(streak_award)
    db_session.flush()

    db_session.add(
        PointTransaction(
            student_id=stu1.id,
            transaction_type="streak_bonus",
            points=5,
            description="3-day solving streak milestone bonus",
            scoring_config_version=1,
            related_event_id=streak_award.id,
            idempotency_key=f"test:streak:{stu1.id}:3",
            is_demo=False,
            created_at=day1_utc,
        )
    )
    db_session.add(
        LeaderboardSnapshot(
            competition_day=1,
            student_id=stu1.id,
            rank_position=1,
            total_points=50,
            solved_count=1,
            time_bonus_points=15,
            longest_streak=1,
            earliest_accepted_at=day1_utc,
            is_final=True,
            is_demo=False,
            snapshot_created_at=day1_utc,
        )
    )
    db_session.add(
        Notification(
            student_id=stu1.id,
            type="system",
            title="Profile Verified",
            message="Unrelated system alert.",
            link="/profile",
            is_read=False,
            is_demo=False,
            created_at=day1_utc,
        )
    )
    db_session.commit()

    # Draft + published announcements
    ann_pub = client.post(
        "/api/v1/admin/announcements",
        headers={"Authorization": f"Bearer {super_tok}"},
        json={"title": "Welcome Notice", "message": "Event started.", "type": "Important"},
    ).json()["data"]["id"]
    client.post(
        f"/api/v1/admin/announcements/{ann_pub}/publish",
        headers={"Authorization": f"Bearer {super_tok}"},
    )
    client.post(
        "/api/v1/admin/announcements",
        headers={"Authorization": f"Bearer {super_tok}"},
        json={"title": "Draft Notice", "message": "Scheduled.", "type": "General"},
    )

    return {
        "super_admin": super_admin,
        "super_tok": super_tok,
        "club_admin": club_admin,
        "club_tok": club_tok,
        "stu1": stu1,
        "stu1_tok": stu1_tok,
        "stu2": stu2,
        "stu2_tok": stu2_tok,
    }


def test_cleanup_authorization_and_phrase_validation(client: TestClient, db_session: Session):
    env = _seed_full_competition_dataset(client, db_session)
    sub_count_before = db_session.scalar(select(func.count(Submission.id)))
    stu_count_before = db_session.scalar(select(func.count(Student.id)))

    endpoints = (
        "/api/v1/admin/settings/cleanup/submissions-and-communications",
        "/api/v1/admin/settings/cleanup/all-student-data",
    )

    for url in endpoints:
        # Unauthenticated rejected
        r_anon = client.post(url, json={"confirmation_phrase": "CLEAR SUBMISSIONS"})
        assert r_anon.status_code == 401

        # Student token rejected
        r_stu = client.post(
            url,
            headers={"Authorization": f"Bearer {env['stu1_tok']}"},
            json={"confirmation_phrase": "CLEAR SUBMISSIONS"},
        )
        assert r_stu.status_code in (401, 403)

        # Club admin without EDIT_COMPETITION_SETTINGS rejected
        r_club = client.post(
            url,
            headers={"Authorization": f"Bearer {env['club_tok']}"},
            json={"confirmation_phrase": "CLEAR SUBMISSIONS"},
        )
        assert r_club.status_code == 403

    # Invalid confirmation phrases rejected (case-sensitivity / mismatch / swapped phrases)
    r_bad1 = client.post(
        endpoints[0],
        headers={"Authorization": f"Bearer {env['super_tok']}"},
        json={"confirmation_phrase": "clear submissions"},
    )
    assert r_bad1.status_code == 422

    r_bad2 = client.post(
        endpoints[1],
        headers={"Authorization": f"Bearer {env['super_tok']}"},
        json={"confirmation_phrase": "CLEAR SUBMISSIONS"},
    )
    assert r_bad2.status_code == 422

    assert db_session.scalar(select(func.count(Submission.id))) == sub_count_before
    assert db_session.scalar(select(func.count(Student.id))) == stu_count_before


def test_option1_clear_submissions_and_communications(client: TestClient, db_session: Session):
    env = _seed_full_competition_dataset(client, db_session)

    pre_challenges = db_session.scalar(select(func.count(Challenge.id)))
    pre_scoring = db_session.scalar(select(func.count(ScoringConfig.id)))
    pre_ach_defs = db_session.scalar(select(func.count(AchievementDefinition.id)))
    pre_students = db_session.scalar(select(func.count(Student.id)))
    pre_daily_logins = db_session.scalar(select(func.count(DailyLogin.id)))
    pre_adjustments = db_session.scalar(select(func.count(PointAdjustment.id)))
    pre_audits = db_session.scalar(select(func.count(AuditLog.id)))

    res = client.post(
        "/api/v1/admin/settings/cleanup/submissions-and-communications",
        headers={"Authorization": f"Bearer {env['super_tok']}"},
        json={"confirmation_phrase": "CLEAR SUBMISSIONS"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    data = body["data"]
    assert data["operation"] == "submissions_and_communications"
    assert data["status"] == "completed"
    assert data["post_cleanup_verified"] is True

    # Accurate deletion counts returned
    deleted = data["deleted_counts"]
    assert deleted["submissions"] == 2
    assert deleted["announcements"] == 2
    assert deleted["messages"] == 0
    assert deleted["notifications"] >= 4  # 2 review + 2 announcement notifications
    assert deleted["point_transactions_submission_derived"] >= 2  # difficulty + streak (plus active-time bonus if arena)
    assert deleted["streak_milestone_awards"] == 1
    assert deleted["student_achievements"] >= 1
    assert deleted["student_activities_submission_derived"] == 2
    assert data["total_deleted"] == sum(deleted.values())

    # Database post-conditions
    db_session.expire_all()
    assert db_session.scalar(select(func.count(Submission.id))) == 0
    assert db_session.scalar(select(func.count(Announcement.id))) == 0
    assert db_session.scalar(select(func.count(StreakMilestoneAward.id))) == 0
    assert db_session.scalar(select(func.count(StudentAchievement.id))) == 0

    # Preserved student accounts & unrelated records
    assert db_session.scalar(select(func.count(Student.id))) == pre_students == 2
    assert db_session.scalar(select(func.count(DailyLogin.id))) == pre_daily_logins == 1
    assert db_session.scalar(select(func.count(PointAdjustment.id))) == pre_adjustments == 1
    # Unrelated notification + daily_login & manual_adjustment transactions remain
    assert db_session.scalar(select(func.count(Notification.id))) == 1
    remaining_tx_types = set(db_session.scalars(select(PointTransaction.transaction_type)).all())
    assert remaining_tx_types == {"daily_login", "manual_adjustment"}

    # Preserved config, admin, challenges & audit trail (+1 new cleanup audit log)
    assert db_session.scalar(select(func.count(Admin.id))) == 2
    assert db_session.scalar(select(func.count(Challenge.id))) == pre_challenges
    assert db_session.scalar(select(func.count(ScoringConfig.id))) == pre_scoring == 2
    assert db_session.scalar(select(func.count(AchievementDefinition.id))) == pre_ach_defs == 8
    assert db_session.scalar(select(func.count(AuditLog.id))) == pre_audits + 1

    cleanup_audit = db_session.get(AuditLog, data["audit_log_id"])
    assert cleanup_audit is not None
    assert cleanup_audit.action == "CLEANUP_SUBMISSIONS_COMMUNICATIONS"
    assert cleanup_audit.admin_id == env["super_admin"].id
    assert "submissions=2" in cleanup_audit.description

    # Preserved student & admin sessions keep functioning seamlessly
    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {env['stu1_tok']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/admin/challenges",
            headers={"Authorization": f"Bearer {env['super_tok']}"},
        ).status_code
        == 200
    )


def test_option2_clear_all_student_data(client: TestClient, db_session: Session):
    env = _seed_full_competition_dataset(client, db_session)

    pre_challenges = db_session.scalar(select(func.count(Challenge.id)))
    pre_scoring = db_session.scalar(select(func.count(ScoringConfig.id)))
    pre_ach_defs = db_session.scalar(select(func.count(AchievementDefinition.id)))
    pre_audits = db_session.scalar(select(func.count(AuditLog.id)))
    comp_before = db_session.scalar(select(CompetitionSettings).limit(1))
    assert comp_before is not None
    expected_name = comp_before.competition_name
    expected_start = comp_before.start_date
    expected_end = comp_before.end_date

    res = client.post(
        "/api/v1/admin/settings/cleanup/all-student-data",
        headers={"Authorization": f"Bearer {env['super_tok']}"},
        json={"confirmation_phrase": "DELETE ALL STUDENT DATA"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    data = body["data"]
    assert data["operation"] == "all_student_data"
    assert data["status"] == "completed"
    assert data["post_cleanup_verified"] is True

    deleted = data["deleted_counts"]
    assert deleted["students"] == 2
    assert deleted["student_auth_sessions"] >= 3
    assert deleted["submissions"] == 2
    assert deleted["point_transactions"] >= 4
    assert deleted["point_adjustments"] == 1
    assert deleted["daily_logins"] == 1
    assert deleted["streak_milestone_awards"] == 1
    assert deleted["student_achievements"] >= 1
    assert deleted["notifications"] >= 5
    assert deleted["student_activities"] == 3  # 1 login + 1 accepted + 1 rejected
    assert deleted["leaderboard_snapshots"] == 1
    assert deleted["announcements"] == 2
    assert deleted["messages"] == 0
    assert data["total_deleted"] == sum(deleted.values())

    # Verify EVERY student & communication table is 0
    db_session.expire_all()
    assert db_session.scalar(select(func.count(Student.id))) == 0
    assert (
        db_session.scalar(
            select(func.count(AuthSession.id)).where(AuthSession.account_type == "student")
        )
        == 0
    )
    assert db_session.scalar(select(func.count(Submission.id))) == 0
    assert db_session.scalar(select(func.count(PointTransaction.id))) == 0
    assert db_session.scalar(select(func.count(PointAdjustment.id))) == 0
    assert db_session.scalar(select(func.count(DailyLogin.id))) == 0
    assert db_session.scalar(select(func.count(StreakMilestoneAward.id))) == 0
    assert db_session.scalar(select(func.count(StudentAchievement.id))) == 0
    assert db_session.scalar(select(func.count(Notification.id))) == 0
    assert db_session.scalar(select(func.count(StudentActivity.id))) == 0
    assert db_session.scalar(select(func.count(LeaderboardSnapshot.id))) == 0
    assert db_session.scalar(select(func.count(Announcement.id))) == 0

    # Verify admins, admin sessions, challenges, settings, scoring configs, achievement definitions & audit logs preserved
    assert db_session.scalar(select(func.count(Admin.id))) == 2
    assert (
        db_session.scalar(
            select(func.count(AuthSession.id)).where(AuthSession.account_type == "admin")
        )
        == 2
    )
    assert db_session.scalar(select(func.count(Challenge.id))) == pre_challenges
    assert db_session.scalar(select(func.count(ScoringConfig.id))) == pre_scoring == 2
    assert db_session.scalar(select(func.count(AchievementDefinition.id))) == pre_ach_defs == 8
    assert db_session.scalar(select(func.count(AuditLog.id))) == pre_audits + 1

    comp_after = db_session.scalar(select(CompetitionSettings).limit(1))
    assert comp_after is not None
    assert comp_after.competition_name == expected_name
    assert comp_after.start_date == expected_start
    assert comp_after.end_date == expected_end

    cleanup_audit = db_session.get(AuditLog, data["audit_log_id"])
    assert cleanup_audit is not None
    assert cleanup_audit.action == "CLEANUP_ALL_STUDENT_DATA"

    # Admin session still works and old student session is invalidated; new registration still works
    assert (
        client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {env['super_tok']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {env['stu1_tok']}"},
        ).status_code
        == 401
    )
    reg_res = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Fresh Student",
            "reg_no": "2026CSE999",
            "email": "fresh@svce.ac.in",
            "college": "SVCE",
            "department": "CSE",
            "year": "Second Year",
            "leetcode_username": "fresh_lc",
            "password": "FreshPass123!",
            "confirm_password": "FreshPass123!",
        },
    )
    assert reg_res.status_code == 201


def test_failed_cleanup_rolls_back_atomically_and_audits(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    env = _seed_full_competition_dataset(client, db_session)

    pre_notifications = db_session.scalar(select(func.count(Notification.id)))
    pre_announcements = db_session.scalar(select(func.count(Announcement.id)))
    pre_submissions = db_session.scalar(select(func.count(Submission.id)))
    pre_students = db_session.scalar(select(func.count(Student.id)))
    pre_audits = db_session.scalar(select(func.count(AuditLog.id)))

    # Inject an internal error during final post-cleanup count verification after deletes ran
    def _boom(_db):
        raise RuntimeError("Simulated SQL failure mid-transaction SELECT * FROM secret")

    monkeypatch.setattr(cleanup_svc, "_snapshot_preserved_counts", _boom)

    # First call inside clear_submissions_and_communications happens before deletes;
    # trigger failure on the 2nd call (post-delete check!) instead
    calls = {"n": 0}
    real_snapshot = cleanup_svc._snapshot_preserved_counts
    # Restore first, then wrap
    monkeypatch.undo()

    def _fail_on_second(db):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise RuntimeError("Simulated mid-cleanup failure")
        return real_snapshot(db)

    monkeypatch.setattr(cleanup_svc, "_snapshot_preserved_counts", _fail_on_second)

    res = client.post(
        "/api/v1/admin/settings/cleanup/all-student-data",
        headers={"Authorization": f"Bearer {env['super_tok']}"},
        json={"confirmation_phrase": "DELETE ALL STUDENT DATA"},
    )
    assert res.status_code == 500
    detail = res.json()["message"]
    assert "rolled back" in detail.lower()
    assert "sqlite" not in detail.lower() and "sql" not in detail.lower()

    # Complete rollback: zero partial deletions
    db_session.expire_all()
    assert db_session.scalar(select(func.count(Notification.id))) == pre_notifications
    assert db_session.scalar(select(func.count(Announcement.id))) == pre_announcements
    assert db_session.scalar(select(func.count(Submission.id))) == pre_submissions
    assert db_session.scalar(select(func.count(Student.id))) == pre_students

    # Failed cleanup attempt recorded in audit_logs
    assert db_session.scalar(select(func.count(AuditLog.id))) == pre_audits + 1
    failed_audit = db_session.scalar(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(1)
    )
    assert failed_audit is not None
    assert failed_audit.action == "CLEANUP_ALL_STUDENTS_FAILED"
    assert failed_audit.admin_id == env["super_admin"].id
    assert "FAILED" in (failed_audit.reason or "")


def test_option3_reset_all_event_data(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    """Option 3 wipes all event/testing data including challenges, import batches, and audit logs,
    while preserving admins, active admin session, competition settings, scoring configs, and badge defs."""
    from app.models.coding_session import CodingSession, CodingSessionEvent
    from app.models.excel_import_batch import ExcelImportBatch

    env = _seed_full_competition_dataset(client, db_session)

    # Seed an ExcelImportBatch and ensure non-empty challenges & audit logs exist
    db_session.add(
        ExcelImportBatch(
            filename="test_batch.xlsx",
            admin_id=env["super_admin"].id,
            admin_name=env["super_admin"].name,
            total_non_empty_rows=2,
            valid_rows_count=2,
            assigned_count=2,
            pooled_count=0,
            replaced_count=0,
            skipped_conflicts_count=0,
            skipped_invalid_count=0,
            missing_slots_remaining=28,
            summary_message="Test import batch",
        )
    )
    db_session.commit()

    pre_admins = db_session.scalar(select(func.count(Admin.id)))
    pre_admin_sessions = db_session.scalar(
        select(func.count(AuthSession.id)).where(AuthSession.account_type == "admin")
    )
    pre_settings = db_session.scalar(select(CompetitionSettings).limit(1))
    assert pre_settings is not None
    pre_start = pre_settings.start_date
    pre_end = pre_settings.end_date
    pre_name = pre_settings.competition_name
    pre_scoring = db_session.scalar(select(func.count(ScoringConfig.id)))
    pre_ach_defs = db_session.scalar(select(func.count(AchievementDefinition.id)))
    pre_challenges = db_session.scalar(select(func.count(Challenge.id)))
    pre_audits = db_session.scalar(select(func.count(AuditLog.id)))
    assert pre_challenges > 0
    assert pre_audits > 0

    # Auth & phrase guards
    assert (
        client.post(
            "/api/v1/admin/settings/cleanup/reset-all-event-data",
            json={"confirmation_phrase": "RESET FOR TESTING"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/admin/settings/cleanup/reset-all-event-data",
            headers={"Authorization": f"Bearer {env['stu1_tok']}"},
            json={"confirmation_phrase": "RESET FOR TESTING"},
        ).status_code
        in (401, 403)
    )
    assert (
        client.post(
            "/api/v1/admin/settings/cleanup/reset-all-event-data",
            headers={"Authorization": f"Bearer {env['super_tok']}"},
            json={"confirmation_phrase": "WRONG PHRASE"},
        ).status_code
        == 422
    )

    # Atomic rollback check on simulated mid-reset failure
    calls = {"n": 0}
    real_snapshot = cleanup_svc._snapshot_preserved_counts

    def _fail_on_second(db):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise RuntimeError("Simulated mid-reset failure")
        return real_snapshot(db)

    monkeypatch.setattr(cleanup_svc, "_snapshot_preserved_counts", _fail_on_second)
    fail_res = client.post(
        "/api/v1/admin/settings/cleanup/reset-all-event-data",
        headers={"Authorization": f"Bearer {env['super_tok']}"},
        json={"confirmation_phrase": "RESET FOR TESTING"},
    )
    assert fail_res.status_code == 500
    monkeypatch.undo()
    db_session.expire_all()
    assert db_session.scalar(select(func.count(Challenge.id))) == pre_challenges
    assert db_session.scalar(select(func.count(Student.id))) > 0

    # Execute full Reset All Event Data cleanly
    res = client.post(
        "/api/v1/admin/settings/cleanup/reset-all-event-data",
        headers={"Authorization": f"Bearer {env['super_tok']}"},
        json={"confirmation_phrase": "RESET FOR TESTING"},
    )
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert data["operation"] == "reset_all_event_data"
    assert data["status"] == "completed"
    assert data["audit_log_id"] is None
    assert data["post_cleanup_verified"] is True
    assert data["deleted_counts"]["challenges"] == pre_challenges
    assert data["deleted_counts"]["excel_import_batches"] == 1
    assert data["deleted_counts"]["audit_logs"] >= pre_audits

    db_session.expire_all()
    # Every wiped table must be strictly 0
    for model in (
        Student,
        Challenge,
        ExcelImportBatch,
        Submission,
        CodingSession,
        CodingSessionEvent,
        PointTransaction,
        PointAdjustment,
        DailyLogin,
        StreakMilestoneAward,
        StudentAchievement,
        Notification,
        StudentActivity,
        LeaderboardSnapshot,
        Announcement,
        AuditLog,
    ):
        assert db_session.scalar(select(func.count(model.id))) == 0, f"{model.__tablename__} not empty"
    assert (
        db_session.scalar(
            select(func.count(AuthSession.id)).where(AuthSession.account_type == "student")
        )
        == 0
    )

    # Strictly preserved tables & admin session stays active
    assert db_session.scalar(select(func.count(Admin.id))) == pre_admins
    assert (
        db_session.scalar(
            select(func.count(AuthSession.id)).where(AuthSession.account_type == "admin")
        )
        == pre_admin_sessions
    )
    post_settings = db_session.scalar(select(CompetitionSettings).limit(1))
    assert post_settings is not None
    assert post_settings.start_date == pre_start
    assert post_settings.end_date == pre_end
    assert post_settings.competition_name == pre_name
    assert db_session.scalar(select(func.count(ScoringConfig.id))) == pre_scoring
    assert db_session.scalar(select(func.count(AchievementDefinition.id))) == pre_ach_defs

    # Admin stays logged in and dashboard handles completely empty state cleanly
    assert (
        client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {env['super_tok']}"},
        ).status_code
        == 200
    )
    dash = client.get(
        "/api/v1/admin/dashboard",
        headers={"Authorization": f"Bearer {env['super_tok']}"},
    )
    assert dash.status_code == 200
    assert dash.json()["data"]["total_registered_students"] == 0
    assert dash.json()["data"]["assigned_challenges"] == 0
    assert dash.json()["data"]["pending_submissions"] == 0
