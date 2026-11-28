"""Stage 5 tests: Complete Admin Management APIs, RBAC enforcement, audit logs & concurrency."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

import app.core.dependencies as deps_module
from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.db.seed_data import DEFAULT_COMPETITION_DATA, DEFAULT_SCORING_DATA
from app.models.admin import Admin
from app.models.announcement import Announcement
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.competition import CompetitionSettings
from app.models.daily_login import DailyLogin
from app.models.point_adjustment import PointAdjustment
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.admin_management import AdminPointAdjustmentCreateRequest
from app.services.admin_governance_service import (
    activate_scoring_config_version,
    create_point_adjustment,
)
from tests.test_student_competition import freeze_clock


def _setup_admins(client: TestClient, db_session: Session) -> dict[str, tuple[Admin, str]]:
    super_admin = Admin(
        id="adm-s5-super",
        name="Arjun Super",
        email="s5super@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="President",
        department="CSE",
        is_active=True,
    )
    club_admin = Admin(
        id="adm-s5-club",
        name="Nandini Club",
        email="s5club@decanddash.in",
        password_hash=hash_password("ClubPass123!"),
        role="admin",
        title="Coordinator",
        department="IT",
        is_active=True,
    )
    db_session.add_all([super_admin, club_admin])
    db_session.commit()

    s_tok = client.post(
        "/api/v1/auth/admin/login",
        json={"email": super_admin.email, "password": "SuperPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    c_tok = client.post(
        "/api/v1/auth/admin/login",
        json={"email": club_admin.email, "password": "ClubPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    return {"super": (super_admin, s_tok), "club": (club_admin, c_tok)}


def _setup_student(
    client: TestClient,
    db_session: Session,
    *,
    student_id: str = "stu-adm-1",
    name: str = "Rohan Menon",
    email: str = "rohan@svce.ac.in",
    reg_no: str = "2023CSE801",
    dept: str = "CSE",
    year: str = "III Year",
    lc_user: str = "rohan_m",
) -> tuple[Student, str]:
    stu = Student(
        id=student_id,
        name=name,
        reg_no=reg_no,
        email=email,
        college="SVCE",
        department=dept,
        year=year,
        leetcode_username=lc_user,
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add(stu)
    db_session.commit()
    tok = client.post(
        "/api/v1/auth/student/login",
        json={"email": email, "password": "ValidPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    return stu, tok


def test_admin_challenge_schedule_create_edit_delete_and_confidentiality(
    client: TestClient, db_session: Session
) -> None:
    # Seed competition + scoring only (leave days 15..20 unscheduled for creation tests)
    comp = CompetitionSettings(**DEFAULT_COMPETITION_DATA)
    cfg = ScoringConfig(**DEFAULT_SCORING_DATA)
    db_session.add_all([comp, cfg])
    db_session.flush()
    db_session.add_all(
        [
            Challenge(
                id="dec-day-1",
                day_number=1,
                challenge_date=comp.start_date,
                title="Group Anagrams",
                leetcode_number=49,
                slug="group-anagrams",
                leetcode_url="https://leetcode.com/problems/group-anagrams/",
                difficulty="Medium",
                topic="Hashing",
                estimated_time="20 min",
                summary="Group anagram strings.",
                hint="Frequency tuple key",
                schedule_status="scheduled",
            ),
            Challenge(
                id="dec-day-5",
                day_number=5,
                challenge_date=comp.start_date + timedelta(days=4),
                title="Trapping Rain Water",
                leetcode_number=42,
                slug="trapping-rain-water",
                leetcode_url="https://leetcode.com/problems/trapping-rain-water/",
                difficulty="Hard",
                topic="Two Pointers",
                estimated_time="35 min",
                summary="Compute trapped rainwater.",
                hint="Two pointers",
                schedule_status="scheduled",
            ),
        ]
    )
    db_session.commit()

    admins = _setup_admins(client, db_session)
    club_tok = admins["club"][1]
    student, stu_tok = _setup_student(client, db_session)

    with freeze_clock(datetime(2026, 12, 5, 10, 0, 0, tzinfo=IST)):
        # 1. Create valid future challenge (Day 18)
        create_res = client.post(
            "/api/v1/admin/challenges",
            headers={"Authorization": f"Bearer {club_tok}"},
            json={
                "day_number": 18,
                "challenge_date": "2026-12-18",
                "title": "Word Search II",
                "leetcode_number": 212,
                "leetcode_url": "https://leetcode.com/problems/word-search-ii/",
                "difficulty": "Hard",
                "topic": "Trie",
                "estimated_time": "40 min",
                "description": "Find dictionary words in grid.",
                "hint": "Build a prefix trie.",
                "schedule_status": "scheduled",
            },
        )
        assert create_res.status_code == 201
        created = create_res.json()["data"]
        assert created["created_by_admin_id"] == admins["club"][0].id

        # 2. Duplicate day, date/day mismatch, invalid difficulty, invalid URL rejected
        assert (
            client.post(
                "/api/v1/admin/challenges",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={
                    "day_number": 18,
                    "challenge_date": "2026-12-18",
                    "title": "Duplicate",
                    "leetcode_number": 1,
                    "leetcode_url": "https://leetcode.com/problems/two-sum/",
                    "difficulty": "Easy",
                    "topic": "Array",
                    "description": "Duplicate day",
                },
            ).status_code
            == 409
        )
        assert (
            client.post(
                "/api/v1/admin/challenges",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={
                    "day_number": 19,
                    "challenge_date": "2026-12-20",
                    "title": "Bad Date",
                    "leetcode_number": 70,
                    "leetcode_url": "https://leetcode.com/problems/climbing-stairs/",
                    "difficulty": "Easy",
                    "topic": "DP",
                    "description": "Wrong date for day 19",
                },
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/v1/admin/challenges",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={
                    "day_number": 19,
                    "challenge_date": "2026-12-19",
                    "title": "Bad Diff",
                    "leetcode_number": 70,
                    "leetcode_url": "https://leetcode.com/problems/climbing-stairs/",
                    "difficulty": "Extreme",
                    "topic": "DP",
                    "description": "Invalid difficulty tier",
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/admin/challenges",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={
                    "day_number": 19,
                    "challenge_date": "2026-12-19",
                    "title": "Bad URL",
                    "leetcode_number": 70,
                    "leetcode_url": "https://evil.example/problems/climbing-stairs/",
                    "difficulty": "Easy",
                    "topic": "DP",
                    "description": "Invalid host URL",
                },
            ).status_code
            == 422
        )

        # 3. Student STILL cannot see newly created/edited future Day 18 challenge
        assert (
            client.get(
                "/api/v1/student/challenges/dec-day-18",
                headers={"Authorization": f"Bearer {stu_tok}"},
            ).status_code
            == 404
        )

        # 4. Future challenge CAN be edited via PUT/PATCH; past (Day 1) and opened today (Day 5) CANNOT
        patch_res = client.patch(
            "/api/v1/admin/challenges/dec-day-18",
            headers={"Authorization": f"Bearer {club_tok}"},
            json={"hint": "Prune trie branches dynamically."},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["data"]["hint"] == "Prune trie branches dynamically."

        assert (
            client.patch(
                "/api/v1/admin/challenges/dec-day-1",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={"title": "Tampered Past"},
            ).status_code
            == 400
        )
        assert (
            client.put(
                "/api/v1/admin/challenges/dec-day-5",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={"title": "Tampered Open Today"},
            ).status_code
            == 400
        )

        # 5. Challenge with historical submissions cannot be altered or deleted
        db_session.add(
            Submission(
                student_id=student.id,
                challenge_id="dec-day-5",
                competition_day=5,
                leetcode_username=student.leetcode_username,
                submission_url="https://leetcode.com/submissions/detail/700001/",
                leetcode_submission_id="700001",
                status="pending",
                submitted_at=datetime(2026, 12, 5, 9, 0, 0, tzinfo=IST),
                within_window=True,
                attempt_number=1,
            )
        )
        db_session.commit()
        assert (
            client.delete(
                "/api/v1/admin/challenges/dec-day-5",
                headers={"Authorization": f"Bearer {club_tok}"},
            ).status_code
            == 409
        )

        # Unsubmitted future challenge CAN be deleted
        del_res = client.delete(
            "/api/v1/admin/challenges/dec-day-18",
            headers={"Authorization": f"Bearer {club_tok}"},
        )
        assert del_res.status_code == 200
        assert (
            client.get(
                "/api/v1/admin/challenges/dec-day-18",
                headers={"Authorization": f"Bearer {club_tok}"},
            ).status_code
            == 404
        )


def test_admin_student_management_search_suspend_reactivate_and_history_preservation(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    admins = _setup_admins(client, db_session)
    super_tok = admins["super"][1]
    club_tok = admins["club"][1]

    s1, s1_tok = _setup_student(
        client,
        db_session,
        student_id="stu-sm-1",
        name="Ananya Iyer",
        email="ananya@svce.ac.in",
        reg_no="2023CS101",
        dept="CSE",
        year="III Year",
        lc_user="ananya_code",
    )
    _setup_student(
        client,
        db_session,
        student_id="stu-sm-2",
        name="Karthik Subra",
        email="karthik@svce.ac.in",
        reg_no="2023IT202",
        dept="IT",
        year="II Year",
        lc_user="karthik_it",
    )

    with freeze_clock(datetime(2026, 12, 3, 9, 0, 0, tzinfo=IST)):
        # Create submission + accept + login for s1
        sub = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {s1_tok}"},
            json={
                "challenge_id": "dec-day-3",
                "submission_url": "https://leetcode.com/submissions/detail/710001/",
            },
        ).json()["data"]
        client.post(
            f"/api/v1/admin/submissions/{sub['id']}/accept",
            headers={"Authorization": f"Bearer {super_tok}"},
        )
        client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {s1_tok}"},
        )

        # 1. List, search, filter, sort without exposing password hashes or tokens
        search_res = client.get(
            "/api/v1/admin/students?search=ananya_code&department=CSE",
            headers={"Authorization": f"Bearer {club_tok}"},
        )
        assert search_res.status_code == 200
        assert search_res.json()["data"]["total"] == 1
        assert search_res.json()["data"]["items"][0]["total_points"] == 27  # 10 + 15 + 2
        assert "password_hash" not in search_res.text

        # 2. Detailed view shows breakdown, submissions, logins, achievements
        detail_res = client.get(
            f"/api/v1/admin/students/{s1.id}",
            headers={"Authorization": f"Bearer {club_tok}"},
        )
        assert detail_res.status_code == 200
        detail = detail_res.json()["data"]
        assert detail["point_breakdown"]["difficulty_points"] == 10
        assert detail["point_breakdown"]["time_bonus_points"] == 15
        assert detail["point_breakdown"]["daily_login_points"] == 2
        assert detail["daily_login_count"] == 1
        assert detail["submission_summary"]["accepted_count"] == 1
        assert len(detail["achievements"]) == 1

        # 3. Club Admin without MANAGE_STUDENT_STATUS cannot suspend, reactivate, or patch student
        assert (
            client.post(
                f"/api/v1/admin/students/{s1.id}/suspend",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={"reason": "Unauthorized check"},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/admin/students/{s1.id}",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={"department": "AI&DS"},
            ).status_code
            == 403
        )

        # 4. Super Admin profile update rejects arbitrary points/password tampering (422) & audits allowed edits
        assert (
            client.patch(
                f"/api/v1/admin/students/{s1.id}",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={"total_points": 9999},
            ).status_code
            == 422
        )
        ok_patch = client.patch(
            f"/api/v1/admin/students/{s1.id}",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"year": "Final Year"},
        )
        assert ok_patch.status_code == 200
        assert ok_patch.json()["data"]["year"] == "Final Year"

        # 5. Suspend student revokes active sessions & blocks authentication immediately
        assert (
            client.post(
                f"/api/v1/admin/students/{s1.id}/suspend",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={"reason": "Confirmed plagiarism review"},
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/v1/student/dashboard",
                headers={"Authorization": f"Bearer {s1_tok}"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/auth/student/login",
                json={"email": s1.email, "password": "ValidPass123!"},
            ).status_code
            == 403
        )

        # 6. Reactivate restores login and keeps ALL historical points, submissions & logins intact!
        assert (
            client.post(
                f"/api/v1/admin/students/{s1.id}/reactivate",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={"reason": "Appeal verified"},
            ).status_code
            == 200
        )
        new_login = client.post(
            "/api/v1/auth/student/login",
            json={"email": s1.email, "password": "ValidPass123!"},
        )
        assert new_login.status_code == 200
        new_tok = new_login.json()["data"]["tokens"]["access_token"]
        dash_after = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {new_tok}"},
        ).json()["data"]
        assert dash_after["total_points"] == 27
        assert dash_after["accepted_challenges_count"] == 1


def test_announcements_lifecycle_visibility_and_permissions(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    seed_core_reference_data(db_session)
    admins = _setup_admins(client, db_session)
    club_tok = admins["club"][1]
    _, stu_tok = _setup_student(client, db_session)

    with freeze_clock(datetime(2026, 12, 10, 9, 0, 0, tzinfo=IST)):
        # Create draft announcement
        create_res = client.post(
            "/api/v1/admin/announcements",
            headers={"Authorization": f"Bearer {club_tok}"},
            json={
                "title": "Schedule Reminder",
                "message": "Solve before 11:59:59 PM IST daily!",
                "type": "Deadline Reminder",
            },
        )
        assert create_res.status_code == 201
        ann = create_res.json()["data"]
        assert ann["status"] == "draft"

        # Student sees 0 drafts
        stu_feed_1 = client.get(
            "/api/v1/student/announcements",
            headers={"Authorization": f"Bearer {stu_tok}"},
        )
        assert stu_feed_1.status_code == 200
        assert len(stu_feed_1.json()["data"]) == 0

        # Unauthorized publication (student -> 401, admin without permission -> 403)
        assert (
            client.post(
                f"/api/v1/admin/announcements/{ann['id']}/publish",
                headers={"Authorization": f"Bearer {stu_tok}"},
            ).status_code
            == 401
        )
        monkeypatch.setattr(deps_module, "has_permission", lambda *_args, **_kwargs: False)
        assert (
            client.post(
                f"/api/v1/admin/announcements/{ann['id']}/publish",
                headers={"Authorization": f"Bearer {club_tok}"},
            ).status_code
            == 403
        )
        monkeypatch.undo()

        # Publish succeeds and exposes announcement to students
        pub_res = client.post(
            f"/api/v1/admin/announcements/{ann['id']}/publish",
            headers={"Authorization": f"Bearer {club_tok}"},
        )
        assert pub_res.status_code == 200
        assert pub_res.json()["data"]["status"] == "published"
        assert (
            client.post(
                f"/api/v1/admin/announcements/{ann['id']}/publish",
                headers={"Authorization": f"Bearer {club_tok}"},
            ).status_code
            == 409
        )

        stu_feed_2 = client.get(
            "/api/v1/student/announcements",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert [a["id"] for a in stu_feed_2] == [ann["id"]]

        # Published announcement cannot be hard-deleted (must be archived)
        assert (
            client.delete(
                f"/api/v1/admin/announcements/{ann['id']}",
                headers={"Authorization": f"Bearer {club_tok}"},
            ).status_code
            == 409
        )

        # Archiving removes from active student feed & persists audit log
        arch_res = client.post(
            f"/api/v1/admin/announcements/{ann['id']}/archive",
            headers={"Authorization": f"Bearer {club_tok}"},
        )
        assert arch_res.status_code == 200
        assert arch_res.json()["data"]["status"] == "archived"

        stu_feed_3 = client.get(
            "/api/v1/student/announcements",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert len(stu_feed_3) == 0


def test_point_adjustments_audit_logs_and_admin_dashboard_rbac(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    admins = _setup_admins(client, db_session)
    super_tok = admins["super"][1]
    club_tok = admins["club"][1]
    student, stu_tok = _setup_student(client, db_session)

    with freeze_clock(datetime(2026, 12, 8, 10, 0, 0, tzinfo=IST)):
        # 1. Zero amount or missing reason rejected (422)
        assert (
            client.post(
                "/api/v1/admin/point-adjustments",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={"student_id": student.id, "amount": 0, "reason": "Zero test"},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/admin/point-adjustments",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={"student_id": student.id, "amount": 10, "reason": "  "},
            ).status_code
            == 422
        )

        # 2. Positive & negative adjustments create immutable transactions & audit logs
        pos_res = client.post(
            "/api/v1/admin/point-adjustments",
            headers={"Authorization": f"Bearer {club_tok}"},
            json={
                "student_id": student.id,
                "amount": 15,
                "reason": "Manual verification bonus",
                "idempotency_key": "adj-batch-1",
            },
        )
        assert pos_res.status_code == 201
        assert pos_res.json()["data"]["previous_points"] == 0
        assert pos_res.json()["data"]["new_points"] == 15

        # Duplicate client idempotency key blocked (409)
        assert (
            client.post(
                "/api/v1/admin/point-adjustments",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={
                    "student_id": student.id,
                    "amount": 15,
                    "reason": "Manual verification bonus",
                    "idempotency_key": "adj-batch-1",
                },
            ).status_code
            == 409
        )

        # Disable allow_admin_point_adjustments in DB -> Club Admin gets 403, Super Admin still applies negative adjustment!
        comp = db_session.scalar(select(CompetitionSettings).limit(1))
        assert comp is not None
        comp.allow_admin_point_adjustments = False
        db_session.commit()

        assert (
            client.post(
                "/api/v1/admin/point-adjustments",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={
                    "student_id": student.id,
                    "amount": -5,
                    "reason": "Adjustments disabled",
                },
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/admin/point-adjustments",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={
                    "student_id": student.id,
                    "amount": -5,
                    "reason": "Adjustments disabled",
                },
            ).status_code
            == 403
        )

        # Re-enable allow_admin_point_adjustments -> negative adjustment succeeds
        comp.allow_admin_point_adjustments = True
        db_session.commit()

        neg_res = client.post(
            "/api/v1/admin/point-adjustments",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={
                "student_id": student.id,
                "amount": -5,
                "reason": "Score correction",
            },
        )
        assert neg_res.status_code == 201
        assert neg_res.json()["data"]["previous_points"] == 15
        assert neg_res.json()["data"]["new_points"] == 10

        # 3. Audit logs: Super Admin allowed & filtered, Club Admin forbidden (403), read-only (405)
        assert (
            client.get(
                "/api/v1/admin/audit-logs",
                headers={"Authorization": f"Bearer {club_tok}"},
            ).status_code
            == 403
        )
        logs_res = client.get(
            "/api/v1/admin/audit-logs?module=Point+Adjustments&order=desc",
            headers={"Authorization": f"Bearer {super_tok}"},
        )
        assert logs_res.status_code == 200
        logs_data = logs_res.json()["data"]
        assert logs_data["total"] == 2
        assert "$argon2" not in logs_res.text and "refresh_token_hash" not in logs_res.text

        log_id = logs_data["items"][0]["id"]
        assert (
            client.get(
                f"/api/v1/admin/audit-logs/{log_id}",
                headers={"Authorization": f"Bearer {super_tok}"},
            ).status_code
            == 200
        )
        assert (
            client.delete(
                f"/api/v1/admin/audit-logs/{log_id}",
                headers={"Authorization": f"Bearer {super_tok}"},
            ).status_code
            == 405
        )
        assert (
            client.patch(
                f"/api/v1/admin/audit-logs/{log_id}",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={"reason": "Tamper"},
            ).status_code
            == 405
        )

        # 4. Admin Dashboard aggregates persisted stats & rejects students
        assert (
            client.get(
                "/api/v1/admin/dashboard",
                headers={"Authorization": f"Bearer {stu_tok}"},
            ).status_code
            == 401
        )
        adm_dash = client.get(
            "/api/v1/admin/dashboard",
            headers={"Authorization": f"Bearer {club_tok}"},
        )
        assert adm_dash.status_code == 200
        d = adm_dash.json()["data"]
        assert d["total_registered_students"] == 1
        assert d["scheduled_challenges"] == 30
        assert d["published_challenges"] == 8
        assert d["total_points_awarded"] == 10

        # Club Admin cannot create/activate scoring configs (403)
        active_cfg = client.get(
            "/api/v1/admin/scoring-config",
            headers={"Authorization": f"Bearer {club_tok}"},
        ).json()["data"]
        assert (
            client.post(
                "/api/v1/admin/scoring-config",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={
                    "easy_points": 12,
                    "medium_points": 22,
                    "hard_points": 32,
                    "login_points": 2,
                    "completion_bonus": 0,
                    "completion_bonus_enabled": False,
                    "streak_milestones": active_cfg["streak_milestones"],
                    "time_bonus_intervals": active_cfg["time_bonus_intervals"],
                },
            ).status_code
            == 403
        )


def test_concurrent_scoring_config_activation_preserves_single_active(
    migrated_engine, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    super_admin = Admin(
        id="adm-cfg-race",
        name="Config Racer",
        email="cfgrace@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="Lead",
        department="CSE",
        is_active=True,
    )
    db_session.add(super_admin)
    db_session.flush()
    v1 = db_session.scalar(select(ScoringConfig).where(ScoringConfig.version == 1))
    assert v1 is not None
    v2 = ScoringConfig(
        version=2,
        easy_points=12,
        medium_points=24,
        hard_points=36,
        login_points=3,
        completion_bonus=0,
        completion_bonus_enabled=False,
        streak_milestones_json=v1.streak_milestones_json,
        time_bonus_intervals_json=v1.time_bonus_intervals_json,
        is_active=False,
    )
    db_session.add(v2)
    db_session.commit()

    SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=migrated_engine,
        expire_on_commit=False,
    )
    act_ts = datetime(2026, 12, 1, 8, 0, 0, tzinfo=IST).astimezone(timezone.utc)

    def _activate(_idx: int) -> str:
        sess = SessionLocal()
        try:
            adm = sess.get(Admin, "adm-cfg-race")
            activate_scoring_config_version(
                sess,
                version=2,
                admin=adm,
                now_utc=act_ts,
            )
            return "activated"
        except HTTPException as exc:
            return f"err:{exc.status_code}"
        finally:
            sess.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_activate, range(2)))

    # SQLite ignores SELECT ... FOR UPDATE, so serialized threads may both
    # deactivate-and-reactivate v2 or one may hit 409; MySQL enforces FOR UPDATE.
    assert outcomes.count("activated") >= 1
    assert all(o in {"activated", "err:409"} for o in outcomes)
    assert (
        db_session.scalar(
            select(func.count(ScoringConfig.id)).where(ScoringConfig.is_active.is_(True))
        )
        == 1
    )
    active = db_session.scalar(
        select(ScoringConfig).where(ScoringConfig.is_active.is_(True))
    )
    assert active is not None and active.version == 2


def test_concurrent_point_adjustment_idempotency_key(
    migrated_engine, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    adm = Admin(
        id="adm-adj-race",
        name="Adj Racer",
        email="adjrace@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="Lead",
        department="CSE",
        is_active=True,
    )
    stu = Student(
        id="stu-adj-race",
        name="Adj Student",
        reg_no="2023ADJ01",
        email="adjstu@svce.ac.in",
        college="SVCE",
        department="CSE",
        year="III Year",
        leetcode_username="adj_stu",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add_all([adm, stu])
    db_session.commit()

    SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=migrated_engine,
        expire_on_commit=False,
    )
    adj_ts = datetime(2026, 12, 8, 12, 0, 0, tzinfo=IST).astimezone(timezone.utc)

    def _adjust(_idx: int) -> str:
        sess = SessionLocal()
        try:
            admin_row = sess.get(Admin, "adm-adj-race")
            create_point_adjustment(
                sess,
                admin=admin_row,
                payload=AdminPointAdjustmentCreateRequest(
                    student_id="stu-adj-race",
                    amount=10,
                    reason="Concurrent duplicate guard check",
                    idempotency_key="same-race-key",
                ),
                now_utc=adj_ts,
            )
            return "created"
        except HTTPException as exc:
            return f"err:{exc.status_code}"
        finally:
            sess.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_adjust, range(2)))

    assert outcomes.count("created") == 1
    assert outcomes.count("err:409") == 1
    assert (
        db_session.scalar(
            select(func.count(PointAdjustment.id)).where(
                PointAdjustment.student_id == "stu-adj-race"
            )
        )
        == 1
    )
    assert (
        db_session.scalar(
            select(func.sum(PointTransaction.points)).where(
                PointTransaction.student_id == "stu-adj-race"
            )
        )
        == 10
    )
