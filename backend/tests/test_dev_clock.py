from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.dev_clock import set_simulated_now
from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.models.admin import Admin
from app.models.student import Student
from tests.test_student_competition import freeze_clock


def test_dev_clock_endpoint_removed_and_authoritative_clock_syncs_both_dashboards(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)

    super_admin = Admin(
        id="adm-clk-super",
        name="Clock Super",
        email="clksuper@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="Lead",
        department="CSE",
        is_active=True,
    )
    student = Student(
        id="stu-clk-1",
        name="Clock Student",
        reg_no="2023CLK01",
        email="clkstu@svce.ac.in",
        college="SVCE",
        department="CSE",
        year="Third Year",
        leetcode_username="clk_stu",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add_all([super_admin, student])
    db_session.commit()

    super_token = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "clksuper@decanddash.in", "password": "SuperPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    stu_token = client.post(
        "/api/v1/auth/student/login",
        json={"email": "clkstu@svce.ac.in", "password": "ValidPass123!"},
    ).json()["data"]["tokens"]["access_token"]

    # Dev Clock HTTP endpoint is no longer exposed in normal application
    assert (
        client.post(
            "/api/v1/admin/dev-clock",
            headers={"Authorization": f"Bearer {super_token}"},
            json={"simulated_ist": "2026-12-01T08:00:00+05:30"},
        ).status_code
        == 404
    )

    # Test-only injectable clock syncs Student & Admin dashboards identically
    scenarios = [
        ("2026-11-30T23:59:00+05:30", "upcoming", 0, 0, False),
        ("2026-12-01T08:00:00+05:30", "active", 1, 1, True),
        ("2026-12-02T08:00:00+05:30", "active", 2, 2, True),
        ("2026-12-30T23:00:00+05:30", "active", 30, 30, True),
        ("2026-12-31T00:00:00+05:30", "completed", 30, 30, False),
    ]
    for iso_ts, expected_status, expected_day, expected_pub, expect_today_elig in scenarios:
        with freeze_clock(datetime.fromisoformat(iso_ts)):
            stu_comp = client.get(
                "/api/v1/student/competition",
                headers={"Authorization": f"Bearer {stu_token}"},
            ).json()["data"]
            adm_dash = client.get(
                "/api/v1/admin/dashboard",
                headers={"Authorization": f"Bearer {super_token}"},
            ).json()["data"]
            adm_settings = client.get(
                "/api/v1/admin/settings",
                headers={"Authorization": f"Bearer {super_token}"},
            ).json()["data"]

            assert stu_comp["status"] == expected_status
            assert adm_dash["competition_status"] == expected_status
            assert adm_settings["event_status"] == expected_status
            assert stu_comp["current_day"] == expected_day
            assert adm_dash["current_day"] == expected_day
            assert adm_dash["published_challenges"] == expected_pub

            if expect_today_elig:
                today_res = client.get(
                    "/api/v1/student/challenges/today",
                    headers={"Authorization": f"Bearer {stu_token}"},
                )
                assert today_res.status_code == 200
                assert today_res.json()["data"]["challenge"]["day_number"] == expected_day
                assert today_res.json()["data"]["can_submit"] is True

    # Production settings strictly block simulation
    prod_settings = Settings(ENVIRONMENT="production", ENABLE_DEV_CLOCK_OVERRIDE=True)
    assert prod_settings.allow_dev_clock_override is False
    try:
        set_simulated_now(
            target_dt=datetime(2026, 12, 1, 8, 0, 0, tzinfo=IST),
            settings=prod_settings,
        )
        assert False, "Expected production dev clock override to raise HTTPException"
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 403
