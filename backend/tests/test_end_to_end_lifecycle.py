from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.models.admin import Admin
from tests.test_student_competition import freeze_clock


def test_complete_end_to_end_competition_lifecycle(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    super_admin = Admin(
        id="adm-e2e-super",
        name="E2E Super Admin",
        email="e2esuper@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="Competition Lead",
        department="CSE",
        is_active=True,
    )
    db_session.add(super_admin)
    db_session.commit()

    # 1. Student registers on Day 1 at 08:15 IST (time bonus slot 08:00-08:59 -> +16 pts)
    t_submit = datetime(2026, 12, 1, 8, 15, 0, tzinfo=IST)
    with freeze_clock(t_submit):
        reg_res = client.post(
            "/api/v1/auth/student/register",
            json={
                "name": "E2E Student",
                "reg_no": "2023E2E01",
                "email": "e2e@svce.ac.in",
                "college": "SVCE",
                "department": "Information Technology",
                "year": "Third Year",
                "leetcode_username": "e2e_coder",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
        )
        assert reg_res.status_code == 201
        stu_token = reg_res.json()["data"]["tokens"]["access_token"]

        # 2. Record daily login (+2 pts)
        dl_res = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        assert dl_res.status_code == 200
        assert dl_res.json()["data"]["awarded_points"] == 2

        # 3. Verify today's challenge is Day 1 and future challenges are hidden
        today_res = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        assert today_res.status_code == 200
        ch1 = today_res.json()["data"]["challenge"]
        assert ch1["day_number"] == 1

        future_res = client.get(
            "/api/v1/student/challenges/dec-day-2",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        assert future_res.status_code in (403, 404)

        # 4. Student submits Day 1 LeetCode URL -> status pending, still 2 pts total
        sub_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_token}"},
            json={
                "challenge_id": ch1["id"],
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/888001/",
            },
        )
        assert sub_res.status_code == 201
        sub_id = sub_res.json()["data"]["id"]
        assert sub_res.json()["data"]["status"] == "pending"

        dash_before = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {stu_token}"},
        ).json()["data"]
        assert dash_before["total_points"] == 2
        assert dash_before["pending_submissions_count"] == 1

    # 5. Admin logs in on Day 2 (delayed verification) -> time bonus must still use Day 1 08:15 IST (+16)
    t_review = datetime(2026, 12, 2, 18, 30, 0, tzinfo=IST)
    with freeze_clock(t_review):
        adm_login = client.post(
            "/api/v1/auth/admin/login",
            json={"email": "e2esuper@decanddash.in", "password": "SuperPass123!"},
        )
        assert adm_login.status_code == 200
        adm_token = adm_login.json()["data"]["tokens"]["access_token"]

        # Token isolation check
        assert (
            client.get(
                "/api/v1/admin/dashboard",
                headers={"Authorization": f"Bearer {stu_token}"},
            ).status_code
            in (401, 403)
        )
        assert (
            client.get(
                "/api/v1/student/dashboard",
                headers={"Authorization": f"Bearer {adm_token}"},
            ).status_code
            in (401, 403)
        )

        # 6. Admin accepts submission -> Day 1 is Medium (20) + 08:15 IST (16) + Login (2) = 38 pts
        acc_res = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers={"Authorization": f"Bearer {adm_token}"},
            json={"reviewer_note": "Verified E2E"},
        )
        assert acc_res.status_code == 200
        assert acc_res.json()["data"]["status"] == "accepted"

        # 7. Admin publishes announcement
        ann_res = client.post(
            "/api/v1/admin/announcements",
            headers={"Authorization": f"Bearer {adm_token}"},
            json={
                "title": "Day 2 Live",
                "message": "Submit before 11:59 PM IST.",
                "type": "Competition Update",
            },
        )
        assert ann_res.status_code == 201
        ann_id = ann_res.json()["data"]["id"]
        assert (
            client.post(
                f"/api/v1/admin/announcements/{ann_id}/publish",
                headers={"Authorization": f"Bearer {adm_token}"},
            ).status_code
            == 200
        )

        # 8. Student verifies updated dashboard, leaderboard, notifications, and announcements
        dash_after = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {stu_token}"},
        ).json()["data"]
        assert dash_after["total_points"] == 22
        assert dash_after["difficulty_points"] == 20
        assert dash_after["time_bonus_points"] == 0
        assert dash_after["daily_login_points"] == 2
        assert dash_after["accepted_challenges_count"] == 1
        assert dash_after["current_rank"] == 1

        lb_res = client.get(
            "/api/v1/student/leaderboard",
            headers={"Authorization": f"Bearer {stu_token}"},
        ).json()["data"]
        assert lb_res["items"][0]["total_points"] == 22
        assert lb_res["items"][0]["rank"] == 1

        ntf_res = client.get(
            "/api/v1/student/notifications",
            headers={"Authorization": f"Bearer {stu_token}"},
        ).json()["data"]
        assert ntf_res["unread_count"] == 2  # accepted + published announcement

        ann_list = client.get(
            "/api/v1/student/announcements",
            headers={"Authorization": f"Bearer {stu_token}"},
        ).json()["data"]
        assert len(ann_list) == 1
        assert ann_list[0]["title"] == "Day 2 Live"

        # 9. Admin applies point adjustment & freezes leaderboard
        stu_id = dash_after["student"]["id"]
        adj_res = client.post(
            "/api/v1/admin/point-adjustments",
            headers={"Authorization": f"Bearer {adm_token}"},
            json={
                "student_id": stu_id,
                "amount": 5,
                "reason": "E2E sportsmanship bonus",
                "idempotency_key": "e2e-adj-1",
            },
        )
        assert adj_res.status_code == 201
        assert adj_res.json()["data"]["new_points"] == 27

        frz_res = client.post(
            "/api/v1/admin/leaderboard/freeze",
            headers={"Authorization": f"Bearer {adm_token}"},
            json={"confirm_with_pending": True, "reason": "E2E final freeze"},
        )
        assert frz_res.status_code == 200
        assert frz_res.json()["data"]["leaderboard_frozen"] is True
        assert frz_res.json()["data"]["items"][0]["total_points"] == 27


def test_two_student_rejection_resubmission_and_challenge_list_contract(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    super_admin = Admin(
        id="adm-e2e-resub",
        name="Resub Super Admin",
        email="resubadmin@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="Competition Lead",
        department="CSE",
        is_active=True,
    )
    db_session.add(super_admin)
    db_session.commit()

    t_day1 = datetime(2026, 12, 1, 9, 15, 0, tzinfo=IST)
    with freeze_clock(t_day1):
        stu_a_res = client.post(
            "/api/v1/auth/student/register",
            json={
                "name": "Student Alpha",
                "reg_no": "2023E2EA1",
                "email": "alpha@svce.ac.in",
                "college": "SVCE",
                "department": "Information Technology",
                "year": "Third Year",
                "leetcode_username": "alpha_lc",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
        )
        assert stu_a_res.status_code == 201
        tok_a = stu_a_res.json()["data"]["tokens"]["access_token"]

        stu_b_res = client.post(
            "/api/v1/auth/student/register",
            json={
                "name": "Student Beta",
                "reg_no": "2023E2EB1",
                "email": "beta@svce.ac.in",
                "college": "SVCE",
                "department": "Information Technology",
                "year": "Third Year",
                "leetcode_username": "beta_lc",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
        )
        assert stu_b_res.status_code == 201
        tok_b = stu_b_res.json()["data"]["tokens"]["access_token"]

        # Unlocked challenges list returns nested challenge metadata for Day 1 only
        ch_list_res = client.get(
            "/api/v1/student/challenges",
            headers={"Authorization": f"Bearer {tok_a}"},
        )
        assert ch_list_res.status_code == 200
        ch_items = ch_list_res.json()["data"]["items"]
        assert len(ch_items) == 1
        assert ch_items[0]["challenge"]["day_number"] == 1
        assert ch_items[0]["challenge"]["title"]
        assert "leetcode_number" not in ch_items[0]["challenge"]
        assert "leetcode_url" not in ch_items[0]["challenge"]
        ch1_id = ch_items[0]["challenge"]["id"]

        # Both students submit on Day 1 at 09:15 IST (09:00-09:59 slot -> +14 time bonus)
        sub_a = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={
                "challenge_id": ch1_id,
                "leetcode_username": "alpha_lc",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/900101/",
            },
        )
        assert sub_a.status_code == 201
        sub_a_id = sub_a.json()["data"]["id"]

        sub_b1 = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_b}"},
            json={
                "challenge_id": ch1_id,
                "leetcode_username": "beta_lc",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/900102/",
            },
        )
        assert sub_b1.status_code == 201
        sub_b1_id = sub_b1.json()["data"]["id"]

        # Admin logs in, accepts Student A, rejects Student B
        adm_tok = client.post(
            "/api/v1/auth/admin/login",
            json={"email": "resubadmin@decanddash.in", "password": "SuperPass123!"},
        ).json()["data"]["tokens"]["access_token"]

        acc_a = client.post(
            f"/api/v1/admin/submissions/{sub_a_id}/accept",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"reviewer_note": "Valid"},
        )
        assert acc_a.status_code == 200
        assert acc_a.json()["data"]["awarded_difficulty_points"] == 20
        assert acc_a.json()["data"]["awarded_time_bonus"] == 0

        rej_b = client.post(
            f"/api/v1/admin/submissions/{sub_b1_id}/reject",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"rejection_reason": "Screenshot URL mismatch"},
        )
        assert rej_b.status_code == 200
        assert rej_b.json()["data"]["status"] == "rejected"
        assert rej_b.json()["data"]["rejection_reason"] == "Screenshot URL mismatch"

    # Student B resubmits at 10:15 IST within the same Day 1 window (+14 time bonus)
    t_resubmit = datetime(2026, 12, 1, 10, 15, 0, tzinfo=IST)
    with freeze_clock(t_resubmit):
        sub_b2 = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_b}"},
            json={
                "challenge_id": ch1_id,
                "leetcode_username": "beta_lc",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/900103/",
            },
        )
        assert sub_b2.status_code == 201
        sub_b2_id = sub_b2.json()["data"]["id"]
        assert sub_b2.json()["data"]["attempt_number"] == 2

        acc_b2 = client.post(
            f"/api/v1/admin/submissions/{sub_b2_id}/accept",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"reviewer_note": "Verified on resubmission"},
        )
        assert acc_b2.status_code == 200
        assert acc_b2.json()["data"]["awarded_difficulty_points"] == 20
        assert acc_b2.json()["data"]["awarded_time_bonus"] == 0

        # History preserves both attempt 1 (rejected) and attempt 2 (accepted)
        hist_b = client.get(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_b}"},
        ).json()["data"]["items"]
        assert len(hist_b) == 2
        statuses = {item["attempt_number"]: item["status"] for item in hist_b}
        assert statuses == {1: "rejected", 2: "accepted"}

        # Ledger & leaderboard reconcile cleanly
        dash_b = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {tok_b}"},
        ).json()["data"]
        assert dash_b["total_points"] == 20
        assert dash_b["accepted_challenges_count"] == 1
        assert dash_b["difficulty_points"] == 20
        assert dash_b["time_bonus_points"] == 0

        lb_items = client.get(
            "/api/v1/student/leaderboard",
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()["data"]["items"]
        assert [row["total_points"] for row in lb_items] == [20, 20]

