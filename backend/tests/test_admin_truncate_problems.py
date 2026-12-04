"""Comprehensive tests for Admin Truncate Problems (Delete Future Problems & Delete All Problems)."""

from datetime import date, datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.coding_session import CodingSession
from app.models.point_transaction import PointTransaction
from app.models.student import Student
from app.models.submission import Submission
from tests.test_student_competition import freeze_clock


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed_admin(db_session: Session) -> str:
    admin = Admin(
        id="adm-trunc-1",
        name="Truncate Admin",
        email="truncate.admin@svce.ac.in",
        password_hash=hash_password("TruncAdmin2026!"),
        role="super_admin",
        title="Competition Lead",
        department="AIT",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    return admin.id


def _login_admin(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "truncate.admin@svce.ac.in", "password": "TruncAdmin2026!"},
    )
    assert res.status_code == 200
    return res.json()["data"]["tokens"]["access_token"]


def _register_student(client: TestClient) -> tuple[str, str]:
    res = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Truncate Student",
            "reg_no": "2127240801190",
            "email": "trunc.stu@svce.ac.in",
            "college": "SVCE",
            "department": "IT",
            "year": "Third Year",
            "leetcode_username": "truncstu",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201
    data = res.json()["data"]
    return data["tokens"]["access_token"], data["student"]["id"]


def test_truncate_problems_authorization_and_phrase_guards(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 3, 10, 0, 0, tzinfo=IST)):
        adm_tok = _login_admin(client)
        stu_tok, _ = _register_student(client)

        # Unauthenticated & student tokens rejected cleanly
        assert (
            client.post(
                "/api/v1/admin/challenges/truncate/future",
                json={"confirmation_phrase": "DELETE FUTURE PROBLEMS", "confirm_execute": True},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/admin/challenges/truncate/future",
                headers=_auth(stu_tok),
                json={"confirmation_phrase": "DELETE FUTURE PROBLEMS", "confirm_execute": True},
            ).status_code
            in (401, 403)
        )
        assert (
            client.post(
                "/api/v1/admin/challenges/truncate/all",
                headers=_auth(stu_tok),
                json={"confirmation_phrase": "DELETE ALL PROBLEMS", "confirm_execute": True},
            ).status_code
            in (401, 403)
        )

        # Wrong phrases & confirm_execute=False rejected with 422 and zero deletions
        assert (
            client.post(
                "/api/v1/admin/challenges/truncate/future",
                headers=_auth(adm_tok),
                json={"confirmation_phrase": "delete future problems", "confirm_execute": True},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/admin/challenges/truncate/all",
                headers=_auth(adm_tok),
                json={"confirmation_phrase": "DELETE FUTURE PROBLEMS", "confirm_execute": True},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/admin/challenges/truncate/all",
                headers=_auth(adm_tok),
                json={"confirmation_phrase": "DELETE ALL PROBLEMS", "confirm_execute": False},
            ).status_code
            == 422
        )
        assert db_session.scalar(select(func.count(Challenge.id))) == 30


def test_truncate_future_and_all_problems_preserve_history_and_rollback(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    seed_core_reference_data(db_session)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 3, 12, 0, 0, tzinfo=IST)):
        adm_tok = _login_admin(client)
        stu_tok, stu_id = _register_student(client)

        # Add an unassigned Problem Pool challenge as well
        pool_res = client.post(
            "/api/v1/admin/challenges",
            headers=_auth(adm_tok),
            json={
                "save_to_pool": True,
                "title": "Extra Pool Problem",
                "leetcode_url": "https://leetcode.com/problems/valid-sudoku/",
                "difficulty": "Medium",
                "topic": "Hashing",
                "description": "Validate sudoku board.",
            },
        )
        assert pool_res.status_code == 201

        # Create historical Accepted submission on Day 1 + Pending submission on Day 3 (today)
        sub_day1 = Submission(
            id="sub-trunc-day1",
            student_id=stu_id,
            challenge_id="dec-day-1",
            competition_day=1,
            submission_mode="coding_arena",
            programming_language="python3",
            source_code="return 1",
            leetcode_username="truncstu",
            status="accepted",
            accepted_day_lock=1,
            submitted_at=datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST).astimezone(timezone.utc),
            within_window=True,
            attempt_number=1,
            awarded_difficulty_points=10,
            awarded_time_bonus=15,
            scoring_config_version=1,
        )
        sub_day3 = Submission(
            id="sub-trunc-day3",
            student_id=stu_id,
            challenge_id="dec-day-3",
            competition_day=3,
            submission_mode="coding_arena",
            programming_language="cpp",
            source_code="return 3;",
            leetcode_username="truncstu",
            status="pending",
            submitted_at=datetime(2026, 12, 3, 10, 0, 0, tzinfo=IST).astimezone(timezone.utc),
            within_window=True,
            attempt_number=1,
        )
        # Also simulate a coding_session attached to Day 5 (future day with FK reference!)
        sess_day5 = CodingSession(
            id="sess-trunc-day5",
            student_id=stu_id,
            challenge_id="dec-day-5",
            competition_day=5,
            session_number=1,
            status="EXITED_UNSUCCESSFUL",
            exit_slot=1,
            rules_accepted=True,
            current_language="python3",
            drafts_json={"python3": "pass"},
        )
        db_session.add_all([sub_day1, sub_day3, sess_day5])
        db_session.commit()

        # --- Option 1: Delete Future Problems ---
        res_fut = client.post(
            "/api/v1/admin/challenges/truncate/future",
            headers=_auth(adm_tok),
            json={"confirmation_phrase": "DELETE FUTURE PROBLEMS", "confirm_execute": True},
        )
        assert res_fut.status_code == 200, res_fut.text
        fut_data = res_fut.json()["data"]
        assert fut_data["operation"] == "future_problems"
        assert fut_data["deleted_count"] == 26  # Days 4, 6..30 deleted
        assert fut_data["archived_count"] == 1  # Day 5 had CodingSession FK -> safely archived!
        assert len(fut_data["cleared_days"]) == 27  # Days 4..30 all cleared!
        assert fut_data["preserved_counts"]["past_and_today_problems"] == 3  # Days 1..3 intact!
        assert fut_data["preserved_counts"]["pool_problems"] == 1
        assert fut_data["preserved_counts"]["submissions"] == 2

        # Dashboard & calendar reflect 3 assigned, 27 missing, 1 pool
        dash1 = client.get("/api/v1/admin/dashboard", headers=_auth(adm_tok)).json()["data"]
        assert dash1["assigned_challenges"] == 3
        assert dash1["published_challenges"] == 3
        assert dash1["missing_challenge_slots"] == 27
        assert dash1["pool_challenges_count"] == 1
        assert dash1["today_challenge_assigned"] is True

        # Repeated Option 1 is safe & idempotent (0 deleted, 0 archived)
        res_fut_rep = client.post(
            "/api/v1/admin/challenges/truncate/future",
            headers=_auth(adm_tok),
            json={"confirmation_phrase": "DELETE FUTURE PROBLEMS", "confirm_execute": True},
        )
        assert res_fut_rep.status_code == 200
        assert res_fut_rep.json()["data"]["deleted_count"] == 0

        # --- Failure & Atomic Rollback Check before Option 2 ---
        def _fail_commit(*_args, **_kwargs):
            raise OperationalError("COMMIT", {}, Exception("simulated truncate db error"))

        monkeypatch.setattr(db_session, "commit", _fail_commit)
        fail_res = client.post(
            "/api/v1/admin/challenges/truncate/all",
            headers=_auth(adm_tok),
            json={"confirmation_phrase": "DELETE ALL PROBLEMS", "confirm_execute": True},
        )
        assert fail_res.status_code == 500
        monkeypatch.undo()

        # Verify Days 1..3 + Pool were NOT touched after rollback!
        dash_after_fail = client.get("/api/v1/admin/dashboard", headers=_auth(adm_tok)).json()["data"]
        assert dash_after_fail["assigned_challenges"] == 3
        assert dash_after_fail["pool_challenges_count"] == 1

        # --- Option 2: Delete All Problems ---
        res_all = client.post(
            "/api/v1/admin/challenges/truncate/all",
            headers=_auth(adm_tok),
            json={"confirmation_phrase": "DELETE ALL PROBLEMS", "confirm_execute": True},
        )
        assert res_all.status_code == 200, res_all.text
        all_data = res_all.json()["data"]
        assert all_data["operation"] == "all_problems"
        # Days 2 + Pool deleted (2), Days 1 & 3 referenced by submissions -> safely archived (2)
        assert all_data["deleted_count"] == 2
        assert all_data["archived_count"] == 2
        assert all_data["cleared_days"] == [1, 2, 3]
        assert all_data["preserved_counts"]["submissions"] == 2
        assert all_data["preserved_counts"]["students"] == 1
        assert all_data["preserved_counts"]["admins"] == 1

        # All active/scheduled/draft/pool challenges are gone; dashboard & student view match cleanly!
        dash_final = client.get("/api/v1/admin/dashboard", headers=_auth(adm_tok)).json()["data"]
        assert dash_final["assigned_challenges"] == 0
        assert dash_final["published_challenges"] == 0
        assert dash_final["missing_challenge_slots"] == 30
        assert dash_final["pool_challenges_count"] == 0
        assert dash_final["today_challenge_assigned"] is False
        assert dash_final["today_challenge_status"] == "unassigned"

        stu_today = client.get("/api/v1/student/challenges/today", headers=_auth(stu_tok)).json()["data"]
        assert stu_today["available"] is False
        assert stu_today["challenge"] is None

        # Historical submissions remain intact & serializable in admin queue (no orphaned FK errors!)
        adm_subs = client.get("/api/v1/admin/submissions", headers=_auth(adm_tok))
        assert adm_subs.status_code == 200
        assert adm_subs.json()["data"]["total"] == 2

        # Repeated Option 2 is safe & idempotent
        res_all_rep = client.post(
            "/api/v1/admin/challenges/truncate/all",
            headers=_auth(adm_tok),
            json={"confirmation_phrase": "DELETE ALL PROBLEMS", "confirm_execute": True},
        )
        assert res_all_rep.status_code == 200
        assert res_all_rep.json()["data"]["deleted_count"] == 0
        assert res_all_rep.json()["data"]["archived_count"] == 0

        # Audit logs recorded both truncate operations
        actions = list(
            db_session.scalars(
                select(AuditLog.action).where(AuditLog.module == "Problem Management")
            ).all()
        )
        assert "TRUNCATE_FUTURE_PROBLEMS" in actions
        assert "TRUNCATE_ALL_PROBLEMS" in actions
