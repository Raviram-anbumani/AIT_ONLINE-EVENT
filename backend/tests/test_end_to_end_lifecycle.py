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
        assert dash_after["total_points"] == 38
        assert dash_after["difficulty_points"] == 20
        assert dash_after["time_bonus_points"] == 16
        assert dash_after["daily_login_points"] == 2
        assert dash_after["accepted_challenges_count"] == 1
        assert dash_after["current_rank"] == 1

        lb_res = client.get(
            "/api/v1/student/leaderboard",
            headers={"Authorization": f"Bearer {stu_token}"},
        ).json()["data"]
        assert lb_res["items"][0]["total_points"] == 38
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
        assert adj_res.json()["data"]["new_points"] == 43

        frz_res = client.post(
            "/api/v1/admin/leaderboard/freeze",
            headers={"Authorization": f"Bearer {adm_token}"},
            json={"confirm_with_pending": True, "reason": "E2E final freeze"},
        )
        assert frz_res.status_code == 200
        assert frz_res.json()["data"]["leaderboard_frozen"] is True
        assert frz_res.json()["data"]["items"][0]["total_points"] == 43
