from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.models.admin import Admin
from tests.test_student_competition import freeze_clock


def _seed_single_admin(db_session: Session) -> str:
    admin = Admin(
        id="adm-e2e-single",
        name="AIT Administrator",
        email="adminofait@svce.ac.in",
        password_hash=hash_password("ait2026"),
        role="super_admin",
        title="Event Administrator",
        department="AIT",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    return admin.id


def test_student_admin_full_synchronization_scenarios_a_through_h(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _seed_single_admin(db_session)

    with freeze_clock(datetime(2026, 12, 1, 8, 15, 0, tzinfo=IST)):
        adm_tok = client.post(
            "/api/v1/auth/admin/login",
            json={"email": "adminofait@svce.ac.in", "password": "ait2026"},
        ).json()["data"]["tokens"]["access_token"]

        # Scenario A — Registration & Admin Visibility
        reg_a = client.post(
            "/api/v1/auth/student/register",
            json={
                "name": "Student One",
                "reg_no": "2127240801073",
                "email": "2024it0098@svce.ac.in",
                "college": "SVCE",
                "department": "Information Technology",
                "year": "Third Year",
                "leetcode_username": "stu_one_lc",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
        )
        assert reg_a.status_code == 201
        tok_a = reg_a.json()["data"]["tokens"]["access_token"]
        stu_a_id = reg_a.json()["data"]["student"]["id"]

        reg_b = client.post(
            "/api/v1/auth/student/register",
            json={
                "name": "Student Two",
                "reg_no": "2127240801074",
                "email": "2024it0099@svce.ac.in",
                "college": "SVCE",
                "department": "Computer Science",
                "year": "Second Year",
                "leetcode_username": "stu_two_lc",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
        )
        assert reg_b.status_code == 201
        tok_b = reg_b.json()["data"]["tokens"]["access_token"]
        stu_b_id = reg_b.json()["data"]["student"]["id"]

        adm_students = client.get(
            "/api/v1/admin/students",
            headers={"Authorization": f"Bearer {adm_tok}"},
        ).json()["data"]["items"]
        assert {s["id"] for s in adm_students} >= {stu_a_id, stu_b_id}

        # Scenario B — Challenge Publishing & Future Confidentiality
        ch2_res = client.get(
            "/api/v1/student/challenges/dec-day-2",
            headers={"Authorization": f"Bearer {tok_a}"},
        )
        assert ch2_res.status_code in (403, 404)

        # Scenario C — Submission Verification & Idempotent Single Scoring
        ch1 = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()["data"]["challenge"]
        sub_a = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={
                "challenge_id": ch1["id"],
                "leetcode_username": "stu_one_lc",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/500001/",
            },
        )
        assert sub_a.status_code == 201
        sub_a_id = sub_a.json()["data"]["id"]

        adm_subs = client.get(
            "/api/v1/admin/submissions?status=pending",
            headers={"Authorization": f"Bearer {adm_tok}"},
        ).json()["data"]["items"]
        assert any(s["id"] == sub_a_id for s in adm_subs)

        acc = client.post(
            f"/api/v1/admin/submissions/{sub_a_id}/accept",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"reviewer_note": "Clean O(NK)"},
        )
        assert acc.status_code == 200
        # Duplicate accept prevented
        acc_dup = client.post(
            f"/api/v1/admin/submissions/{sub_a_id}/accept",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"reviewer_note": "Dup"},
        )
        assert acc_dup.status_code in (400, 409)

        dash_a = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()["data"]
        adm_stu_a = client.get(
            f"/api/v1/admin/students/{stu_a_id}",
            headers={"Authorization": f"Bearer {adm_tok}"},
        ).json()["data"]["student"]
        assert dash_a["total_points"] == 20
        assert adm_stu_a["total_points"] == 20

        # Scenario D — Rejection & Zero Solving Points
        sub_b = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_b}"},
            json={
                "challenge_id": ch1["id"],
                "leetcode_username": "stu_two_lc",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/500002/",
            },
        )
        sub_b_id = sub_b.json()["data"]["id"]
        rej = client.post(
            f"/api/v1/admin/submissions/{sub_b_id}/reject",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"rejection_reason": "Wrong problem link"},
        )
        assert rej.status_code == 200
        hist_b = client.get(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_b}"},
        ).json()["data"]["items"]
        assert hist_b[0]["status"] == "rejected"
        assert hist_b[0]["rejection_reason"] == "Wrong problem link"
        dash_b = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {tok_b}"},
        ).json()["data"]
        assert dash_b["total_points"] == 0

        # Scenario E — Point Adjustment & Leaderboard Sync
        adj = client.post(
            "/api/v1/admin/point-adjustments",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={
                "student_id": stu_a_id,
                "amount": 4,
                "reason": "Sportsmanship",
                "idempotency_key": "sync-adj-1",
            },
        )
        assert adj.status_code == 201
        assert adj.json()["data"]["new_points"] == 24
        lb = client.get(
            "/api/v1/student/leaderboard",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()["data"]["items"]
        assert lb[0]["total_points"] == 24

        # Scenario F — Announcements Publish & Archive Sync
        ann = client.post(
            "/api/v1/admin/announcements",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"title": "Welcome", "message": "Event live!", "type": "General"},
        ).json()["data"]
        client.post(
            f"/api/v1/admin/announcements/{ann['id']}/publish",
            headers={"Authorization": f"Bearer {adm_tok}"},
        )
        stu_anns = client.get(
            "/api/v1/student/announcements",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()["data"]
        assert len(stu_anns) == 1
        client.post(
            f"/api/v1/admin/announcements/{ann['id']}/archive",
            headers={"Authorization": f"Bearer {adm_tok}"},
        )
        stu_anns_after = client.get(
            "/api/v1/student/announcements",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()["data"]
        assert len(stu_anns_after) == 0

        # Scenario G — Competition Date Change Sync
        upd_dates = client.patch(
            "/api/v1/admin/settings",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={
                "start_date": "2026-12-01",
                "end_date": "2026-12-16",
                "confirm_date_change": True,
                "reason": "16-day schedule",
            },
        )
        assert upd_dates.status_code == 200
        assert (
            client.get(
                "/api/v1/student/competition",
                headers={"Authorization": f"Bearer {tok_a}"},
            ).json()["data"]["total_days"]
            == 16
        )

        # Scenario H — Security, Suspension & Isolation
        assert (
            client.get(
                "/api/v1/admin/students",
                headers={"Authorization": f"Bearer {tok_a}"},
            ).status_code
            in (401, 403)
        )
        susp = client.post(
            f"/api/v1/admin/students/{stu_b_id}/suspend",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"reason": "Violation"},
        )
        assert susp.status_code == 200
        assert (
            client.get(
                "/api/v1/student/dashboard",
                headers={"Authorization": f"Bearer {tok_b}"},
            ).status_code
            in (401, 403)
        )


def test_scoring_config_validation_and_file_persistence_across_restart(tmp_path) -> None:
    """Verify malformed scoring configs fail cleanly with 422 and data survives fresh engine/app re-open."""
    from pathlib import Path
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db.base import Base
    from app.db.session import get_db
    from app.main import app

    db_file = tmp_path / "restart_persistence.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    engine1 = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine1)
    Session1 = sessionmaker(autocommit=False, autoflush=False, bind=engine1)

    with Session1() as db:
        seed_core_reference_data(db)
        _seed_single_admin(db)

    def override_get_db_1():
        db = Session1()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db_1
    try:
        with TestClient(app) as client1:
            with freeze_clock(datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)):
                adm_tok = client1.post(
                    "/api/v1/auth/admin/login",
                    json={"email": "adminofait@svce.ac.in", "password": "ait2026"},
                ).json()["data"]["tokens"]["access_token"]

                bad_cfg = client1.post(
                    "/api/v1/admin/scoring-config",
                    headers={"Authorization": f"Bearer {adm_tok}"},
                    json={
                        "easy_points": -5,
                        "medium_points": 20,
                        "hard_points": 30,
                        "login_points": 2,
                        "streak_milestones": [],
                        "time_bonus_intervals": [],
                    },
                )
                assert bad_cfg.status_code == 422

                upd_dates = client1.patch(
                    "/api/v1/admin/settings",
                    headers={"Authorization": f"Bearer {adm_tok}"},
                    json={
                        "start_date": "2026-12-01",
                        "end_date": "2026-12-31",
                        "confirm_date_change": True,
                        "reason": "Extend schedule to 31 days for restart persistence test",
                    },
                )
                assert upd_dates.status_code == 200

                created_ch = client1.post(
                    "/api/v1/admin/challenges",
                    headers={"Authorization": f"Bearer {adm_tok}"},
                    json={
                        "day_number": 31,
                        "challenge_date": "2026-12-31",
                        "title": "Valid Anagram",
                        "leetcode_number": 242,
                        "leetcode_url": "https://leetcode.com/problems/valid-anagram/",
                        "difficulty": "Medium",
                        "topic": "Strings",
                        "estimated_time": "20 min",
                        "description": "Check if t is an anagram of s.",
                        "hint": "Count frequencies.",
                        "schedule_status": "scheduled",
                    },
                )
                assert created_ch.status_code in (200, 201)

                reg = client1.post(
                    "/api/v1/auth/student/register",
                    json={
                        "name": "Persist Student",
                        "reg_no": "2127240801099",
                        "email": "2024it0099@svce.ac.in",
                        "college": "SVCE",
                        "department": "IT",
                        "year": "Third Year",
                        "leetcode_username": "persist_lc",
                        "password": "StrongPassword123!",
                        "confirm_password": "StrongPassword123!",
                    },
                )
                assert reg.status_code == 201
                stu_id = reg.json()["data"]["student"]["id"]
    finally:
        app.dependency_overrides.clear()
        engine1.dispose()

    # Simulate fresh process / engine reconnect
    engine2 = create_engine(db_url, connect_args={"check_same_thread": False})
    Session2 = sessionmaker(autocommit=False, autoflush=False, bind=engine2)

    def override_get_db_2():
        db = Session2()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db_2
    try:
        with TestClient(app) as client2:
            with freeze_clock(datetime(2026, 12, 31, 9, 30, 0, tzinfo=IST)):
                adm_tok2 = client2.post(
                    "/api/v1/auth/admin/login",
                    json={"email": "adminofait@svce.ac.in", "password": "ait2026"},
                ).json()["data"]["tokens"]["access_token"]
                stu_tok2 = client2.post(
                    "/api/v1/auth/student/login",
                    json={"identifier": "2024it0099@svce.ac.in", "password": "StrongPassword123!"},
                ).json()["data"]["tokens"]["access_token"]

                comp = client2.get(
                    "/api/v1/student/competition",
                    headers={"Authorization": f"Bearer {stu_tok2}"},
                ).json()["data"]
                assert comp["total_days"] == 31
                assert comp["end_date"] == "2026-12-31"

                adm_students = client2.get(
                    "/api/v1/admin/students",
                    headers={"Authorization": f"Bearer {adm_tok2}"},
                ).json()["data"]["items"]
                assert any(s["id"] == stu_id for s in adm_students)

                today = client2.get(
                    "/api/v1/student/challenges/today",
                    headers={"Authorization": f"Bearer {stu_tok2}"},
                ).json()["data"]["challenge"]
                assert today["title"] == "Valid Anagram"
                assert today["difficulty"] == "Medium"
    finally:
        app.dependency_overrides.clear()
        engine2.dispose()
