from datetime import date, datetime

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.dev_clock import set_simulated_now
from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.point_transaction import PointTransaction
from tests.test_student_competition import freeze_clock


def _setup_super_and_club_admins(db_session: Session) -> tuple[Admin, Admin]:
    super_admin = Admin(
        id="adm-syscfg-super",
        name="Config Super Admin",
        email="cfgsuper@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="Competition Lead",
        department="CSE",
        is_active=True,
    )
    club_admin = Admin(
        id="adm-syscfg-club",
        name="Config Club Admin",
        email="cfgclub@decanddash.in",
        password_hash=hash_password("ClubPass123!"),
        role="admin",
        title="Reviewer",
        department="IT",
        is_active=True,
    )
    db_session.add_all([super_admin, club_admin])
    db_session.commit()
    return super_admin, club_admin


def _login_admin(client: TestClient, email: str, password: str) -> str:
    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200
    return res.json()["data"]["tokens"]["access_token"]


def _register_student(client: TestClient, suffix: str = "01") -> tuple[str, str]:
    res = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": f"SVCE Student {suffix}",
            "reg_no": f"21272408010{suffix}",
            "email": f"2024it00{suffix}@svce.ac.in",
            "college": "SVCE",
            "department": "Information Technology",
            "year": "Third Year",
            "leetcode_username": f"svce_lc_{suffix}",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201
    data = res.json()["data"]
    return data["tokens"]["access_token"], data["student"]["id"]


def test_dynamic_date_change_lifecycle_and_out_of_range_preservation(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _setup_super_and_club_admins(db_session)

    with freeze_clock(datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)):
        super_tok = _login_admin(client, "cfgsuper@decanddash.in", "SuperPass123!")
        club_tok = _login_admin(client, "cfgclub@decanddash.in", "ClubPass123!")
        stu_tok, _ = _register_student(client, "11")

        # Initial 30-day configuration
        settings_res = client.get(
            "/api/v1/admin/settings",
            headers={"Authorization": f"Bearer {super_tok}"},
        )
        assert settings_res.status_code == 200
        assert settings_res.json()["data"]["total_days"] == 30

        # RBAC: student & club_admin cannot preview or change settings
        assert (
            client.post(
                "/api/v1/admin/settings/preview-date-change",
                headers={"Authorization": f"Bearer {stu_tok}"},
                json={"start_date": "2026-12-05", "end_date": "2026-12-20"},
            ).status_code
            in (401, 403)
        )
        assert (
            client.post(
                "/api/v1/admin/settings/preview-date-change",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={"start_date": "2026-12-05", "end_date": "2026-12-20"},
            ).status_code
            == 403
        )

        # Preview shrinking Dec 1..30 -> Dec 5..20 (16 days)
        prev_res = client.post(
            "/api/v1/admin/settings/preview-date-change",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"start_date": "2026-12-05", "end_date": "2026-12-20"},
        )
        assert prev_res.status_code == 200
        prev = prev_res.json()["data"]
        assert prev["current_total_days"] == 30
        assert prev["proposed_total_days"] == 16
        assert prev["challenges_to_shift"] == 16
        assert prev["out_of_range_challenges"] == 14
        assert prev["requires_confirmation"] is True
        assert prev["requires_reason"] is True

        # Unconfirmed post-launch date edit is rejected with 409
        unconf = client.patch(
            "/api/v1/admin/settings",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"start_date": "2026-12-05", "end_date": "2026-12-20"},
        )
        assert unconf.status_code == 409

        # Confirmed post-launch date edit with reason succeeds transactionally
        upd = client.patch(
            "/api/v1/admin/settings",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={
                "start_date": "2026-12-05",
                "end_date": "2026-12-20",
                "confirm_date_change": True,
                "reason": "Adjusted competition window for semester exams",
            },
        )
        assert upd.status_code == 200
        assert upd.json()["data"]["total_days"] == 16
        assert upd.json()["data"]["start_date"] == "2026-12-05"
        assert upd.json()["data"]["end_date"] == "2026-12-20"

        # All 30 challenge rows preserved; 17..30 marked draft (not deleted)
        total_ch = db_session.scalar(select(func.count(Challenge.id)))
        assert total_ch == 30
        out_of_range_drafts = db_session.scalar(
            select(func.count(Challenge.id)).where(
                Challenge.day_number > 16,
                Challenge.schedule_status == "draft",
            )
        )
        assert out_of_range_drafts == 14

        # Audit log recorded
        audit_cnt = db_session.scalar(
            select(func.count(AuditLog.id)).where(
                AuditLog.action == "COMPETITION_DATES_UPDATED"
            )
        )
        assert audit_cnt >= 1

    # Verify lifecycle across Before -> Day 1 -> Middle -> Last -> After
    # 1) Before Dec 5 -> upcoming
    with freeze_clock(datetime(2026, 12, 4, 12, 0, 0, tzinfo=IST)):
        comp_info = client.get(
            "/api/v1/student/competition",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert comp_info["status"] == "upcoming"
        assert comp_info["total_days"] == 16
        assert comp_info["current_day"] == 0
        today_before = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert today_before["available"] is False
        assert today_before["challenge"] is None

    # 2) Dec 5 -> Day 1 of 16
    with freeze_clock(datetime(2026, 12, 5, 8, 30, 0, tzinfo=IST)):
        cal = client.get(
            "/api/v1/student/calendar",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert cal["total_days"] == 16
        assert cal["current_day"] == 1
        assert len(cal["days"]) == 16
        assert cal["days"][0]["date"] == "2026-12-05"
        assert cal["days"][-1]["date"] == "2026-12-20"
        assert cal["days"][0]["is_locked"] is False
        assert cal["days"][1]["is_locked"] is True

        adm_dash = client.get(
            "/api/v1/admin/dashboard",
            headers={"Authorization": f"Bearer {super_tok}"},
        ).json()["data"]
        assert adm_dash["total_days"] == 16
        assert adm_dash["current_day"] == 1
        assert adm_dash["competition_status"] == "active"

    # 3) Dec 20 -> Final Day 16 of 16
    with freeze_clock(datetime(2026, 12, 20, 10, 0, 0, tzinfo=IST)):
        comp_last = client.get(
            "/api/v1/student/competition",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert comp_last["status"] == "active"
        assert comp_last["current_day"] == 16

    # 4) Dec 21 -> Post-season completed
    with freeze_clock(datetime(2026, 12, 21, 10, 0, 0, tzinfo=IST)):
        comp_after = client.get(
            "/api/v1/student/competition",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert comp_after["status"] == "completed"
        assert comp_after["is_submission_window_open"] is False


def test_scoring_config_single_source_of_truth_and_recalculation(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _setup_super_and_club_admins(db_session)

    with freeze_clock(datetime(2026, 12, 1, 8, 15, 0, tzinfo=IST)):
        super_tok = _login_admin(client, "cfgsuper@decanddash.in", "SuperPass123!")
        stu_tok, stu_id = _register_student(client, "22")

        # Day 1 submission (Medium=20, 08:15 IST=16)
        today_ch = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]["challenge"]
        sub_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_tok}"},
            json={
                "challenge_id": today_ch["id"],
                "leetcode_username": "svce_lc_22",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/777123/",
            },
        )
        assert sub_res.status_code == 201
        sub_id = sub_res.json()["data"]["id"]

        acc = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"reviewer_note": "Valid v1"},
        )
        assert acc.status_code == 200
        assert acc.json()["data"]["awarded_difficulty_points"] == 20
        assert acc.json()["data"]["awarded_time_bonus"] == 0

        # Super Admin creates & activates v2: Easy=15, Medium=25, Hard=40, Login=3
        active_cfg = client.get(
            "/api/v1/admin/scoring-config",
            headers={"Authorization": f"Bearer {super_tok}"},
        ).json()["data"]
        v2_res = client.post(
            "/api/v1/admin/scoring-config",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={
                "easy_points": 15,
                "medium_points": 25,
                "hard_points": 40,
                "login_points": 3,
                "completion_bonus": active_cfg["completion_bonus"],
                "completion_bonus_enabled": active_cfg["completion_bonus_enabled"],
                "streak_milestones": active_cfg["streak_milestones"],
                "coding_time_bonus_enabled": active_cfg["coding_time_bonus_enabled"],
                "coding_time_bonus_tiers": active_cfg["coding_time_bonus_tiers"],
                "time_bonus_intervals": [],
            },
        )
        assert v2_res.status_code == 201
        v2_num = v2_res.json()["data"]["version"]
        act_res = client.post(
            f"/api/v1/admin/scoring-config/{v2_num}/activate",
            headers={"Authorization": f"Bearer {super_tok}"},
        )
        assert act_res.status_code == 200

        # Student scoring-config endpoint immediately reflects v2
        stu_cfg = client.get(
            "/api/v1/student/scoring-config",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert stu_cfg["version"] == v2_num
        assert stu_cfg["medium_points"] == 25
        assert stu_cfg["login_points"] == 3

        # Historical transaction still records v1 before explicit recalculation
        orig_tx = db_session.scalar(
            select(PointTransaction).where(
                PointTransaction.related_submission_id == sub_id,
                PointTransaction.transaction_type == "challenge_difficulty",
            )
        )
        assert orig_tx is not None
        assert orig_tx.scoring_config_version == 1
        assert orig_tx.points == 20

        # Daily login now awards +3 from v2
        dl = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert dl["awarded_points"] == 3

        # Preview recalculation -> +5 delta (25 - 20)
        recalc_prev = client.post(
            "/api/v1/admin/scoring-config/recalculate/preview",
            headers={"Authorization": f"Bearer {super_tok}"},
        )
        assert recalc_prev.status_code == 200
        assert recalc_prev.json()["data"]["affected_submissions_count"] == 1
        assert recalc_prev.json()["data"]["total_delta_points"] == 5

        # Confirm recalculation -> compensating ledger entry created, historical tx untouched
        recalc_apply = client.post(
            "/api/v1/admin/scoring-config/recalculate",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"confirm": True, "reason": "Apply v2 Medium=25 to Day 1"},
        )
        assert recalc_apply.status_code == 200
        assert recalc_apply.json()["data"]["applied"] is True
        assert recalc_apply.json()["data"]["compensating_transactions_created"] == 1

        # Idempotent: second recalculation finds 0 deltas
        recalc_again = client.post(
            "/api/v1/admin/scoring-config/recalculate/preview",
            headers={"Authorization": f"Bearer {super_tok}"},
        )
        assert recalc_again.json()["data"]["affected_submissions_count"] == 0

        # Student dashboard reflects 20 + 0 + 3 + 5 = 28
        dash = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert dash["total_points"] == 28


def test_dev_clock_disabled_in_production() -> None:
    prod_settings = Settings(ENVIRONMENT="production", ENABLE_DEV_CLOCK_OVERRIDE=True)
    assert prod_settings.allow_dev_clock_override is False
    try:
        set_simulated_now(
            target_dt=datetime(2026, 12, 5, 8, 0, 0, tzinfo=IST),
            settings=prod_settings,
        )
        assert False, "Expected HTTPException(403) in production"
    except HTTPException as exc:
        assert exc.status_code == 403


def test_settings_checkboxes_and_fixed_submission_window_enforcement(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _setup_super_and_club_admins(db_session)

    with freeze_clock(datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)):
        super_tok = _login_admin(client, "cfgsuper@decanddash.in", "SuperPass123!")
        stu_tok, stu_id = _register_student(client, "33")

        # 1) Submission window times are read-only and rejected on PATCH
        bad_win = client.patch(
            "/api/v1/admin/settings",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"submission_window_start": "01:00:00"},
        )
        assert bad_win.status_code == 422

        # 2) Disable registration & point adjustments
        upd = client.patch(
            "/api/v1/admin/settings",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={
                "registration_enabled": False,
                "allow_admin_point_adjustments": False,
                "reason": "Testing toggles",
            },
        )
        assert upd.status_code == 200
        assert upd.json()["data"]["registration_enabled"] is False
        assert upd.json()["data"]["allow_admin_point_adjustments"] is False

        # New registration blocked (403) while existing student can still log in
        reg_blocked = client.post(
            "/api/v1/auth/student/register",
            json={
                "name": "Blocked Student",
                "reg_no": "2127240801098",
                "email": "2024it0098@svce.ac.in",
                "college": "SVCE",
                "department": "Information Technology",
                "year": "Third Year",
                "leetcode_username": "blocked_lc",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
        )
        assert reg_blocked.status_code == 403

        existing_login = client.post(
            "/api/v1/auth/student/login",
            json={"email": "2024it0033@svce.ac.in", "password": "StrongPassword123!"},
        )
        assert existing_login.status_code == 200

        # Manual point adjustment blocked (403)
        adj_blocked = client.post(
            "/api/v1/admin/point-adjustments",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={
                "student_id": stu_id,
                "amount": 5,
                "reason": "Should be blocked",
                "idempotency_key": "blocked-adj-1",
            },
        )
        assert adj_blocked.status_code == 403

        # Automatic scoring on accepted submission still works
        ch1_id = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]["challenge"]["id"]
        sub_id = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_tok}"},
            json={
                "challenge_id": ch1_id,
                "leetcode_username": "svce_lc_33",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/777333/",
            },
        ).json()["data"]["id"]
        acc = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={"reviewer_note": "Auto scoring works"},
        )
        assert acc.status_code == 200
        assert acc.json()["data"]["awarded_difficulty_points"] == 20

