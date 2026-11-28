"""Stage 4 tests: Student competition APIs, calendar, future confidentiality, and IST time rules."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.dependencies import get_authoritative_now
from app.core.security import hash_password
from app.core.time_ist import IST, compute_competition_context, is_within_submission_window
from app.db.seed import seed_core_reference_data
from app.main import app
from app.models.admin import Admin
from app.models.challenge import Challenge
from app.models.competition import CompetitionSettings
from app.models.student import Student
from app.models.submission import Submission


@contextmanager
def freeze_clock(dt: datetime):
    previous = app.dependency_overrides.get(get_authoritative_now)
    app.dependency_overrides[get_authoritative_now] = lambda: dt.astimezone(timezone.utc)
    try:
        yield
    finally:
        if previous is not None:
            app.dependency_overrides[get_authoritative_now] = previous
        else:
            app.dependency_overrides.pop(get_authoritative_now, None)


def _create_student_and_login(
    client: TestClient,
    db_session: Session,
    *,
    student_id: str = "stu-comp-1",
    email: str = "comp1@svce.ac.in",
    reg_no: str = "2023CSE101",
    leetcode_username: str = "comp1_lc",
) -> tuple[Student, str]:
    student = Student(
        id=student_id,
        name="Kavya S",
        reg_no=reg_no,
        email=email,
        college="SVCE",
        department="Computer Science",
        year="III Year",
        leetcode_username=leetcode_username,
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add(student)
    db_session.commit()
    res = client.post(
        "/api/v1/auth/student/login",
        json={"email": email, "password": "ValidPass123!"},
    )
    assert res.status_code == 200
    return student, res.json()["data"]["tokens"]["access_token"]


def _create_admin_and_login(
    client: TestClient,
    db_session: Session,
    *,
    email: str = "compadmin@decanddash.in",
    role: str = "admin",
) -> tuple[Admin, str]:
    admin = Admin(
        name="Club Organizer",
        email=email,
        password_hash=hash_password("AdminPass123!"),
        role=role,
        title="Organizer",
        department="CSE",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": email, "password": "AdminPass123!"},
    )
    assert res.status_code == 200
    return admin, res.json()["data"]["tokens"]["access_token"]


def test_student_dashboard_profile_and_competition_info_auth_and_idor(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    db_session.commit()

    # Unauthenticated access rejected
    assert client.get("/api/v1/student/dashboard").status_code == 401
    assert client.get("/api/v1/student/profile").status_code == 401
    assert client.get("/api/v1/student/competition").status_code == 401
    assert client.get("/api/v1/student/calendar").status_code == 401
    assert client.get("/api/v1/student/challenges/today").status_code == 401
    assert client.get("/api/v1/student/challenges").status_code == 401

    student_a, token_a = _create_student_and_login(
        client, db_session, student_id="stu-a", email="a@svce.ac.in", reg_no="2023CSE001"
    )
    student_b, _ = _create_student_and_login(
        client, db_session, student_id="stu-b", email="b@svce.ac.in", reg_no="2023CSE002"
    )

    with freeze_clock(datetime(2026, 12, 5, 10, 0, 0, tzinfo=IST)):
        dash_res = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert dash_res.status_code == 200
        dash = dash_res.json()["data"]
        assert dash["student"]["id"] == student_a.id
        assert dash["competition_status"] == "active"
        assert dash["current_day"] == 5
        assert dash["total_days"] == 30
        assert dash["completed_days"] == 4
        assert dash["today_challenge_available"] is True
        assert dash["today_challenge_id"] == "dec-day-5"
        assert dash["total_points"] == 0
        assert dash["current_streak"] == 0

        # Manipulating student_id query params must still return ONLY authenticated profile
        profile_res = client.get(
            f"/api/v1/student/profile?student_id={student_b.id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert profile_res.status_code == 200
        profile = profile_res.json()["data"]["student"]
        assert profile["id"] == student_a.id
        assert profile["email"] == "a@svce.ac.in"
        assert "password_hash" not in profile_res.text

        comp_res = client.get(
            "/api/v1/student/competition",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert comp_res.status_code == 200
        comp = comp_res.json()["data"]
        assert comp["competition_name"] == "Dec&Dash"
        assert comp["start_date"] == "2026-12-01"
        assert comp["end_date"] == "2026-12-30"
        assert comp["total_days"] == 30
        assert comp["timezone"] == "Asia/Kolkata"
        assert comp["status"] == "active"
        assert comp["current_day"] == 5
        assert comp["is_submission_window_open"] is True
        assert "11:59:59 PM IST" in comp["submission_deadline_policy"]


def test_future_challenge_confidentiality_across_all_student_endpoints(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    db_session.commit()

    _, student_token = _create_student_and_login(client, db_session)
    _, admin_token = _create_admin_and_login(client, db_session)

    future_challenges = (
        db_session.query(Challenge).filter(Challenge.day_number > 5).all()
    )
    assert len(future_challenges) == 25

    with freeze_clock(datetime(2026, 12, 5, 9, 30, 0, tzinfo=IST)):
        # 1. Calendar shows Days 1..5 details and Days 6..30 strict locked placeholders
        cal_res = client.get(
            "/api/v1/student/calendar",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert cal_res.status_code == 200
        cal_days = cal_res.json()["data"]["days"]
        assert len(cal_days) == 30
        for entry in cal_days:
            if entry["day_number"] <= 5:
                assert entry["is_locked"] is False
                assert entry["challenge"] is not None
            else:
                assert entry["is_locked"] is True
                assert entry["state"] == "Upcoming"
                assert entry["challenge"] is None

        # 2. Challenge list (even with difficulty=Hard and large page_size) hides future Hard challenges
        list_res = client.get(
            "/api/v1/student/challenges?page=1&page_size=50&difficulty=Hard",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert list_res.status_code == 200
        list_data = list_res.json()["data"]
        # Days 1..5 have only Day 5 as Hard ("Trapping Rain Water"); Days 6,7,8,18,25,30 must stay hidden
        assert list_data["total"] == 1
        assert [item["challenge"]["day_number"] for item in list_data["items"]] == [5]

        # 3. Direct future challenge access returns identical generic 404 as non-existent challenge
        future_res = client.get(
            "/api/v1/student/challenges/dec-day-6",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        missing_res = client.get(
            "/api/v1/student/challenges/non-existent-id-999",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert future_res.status_code == 404
        assert missing_res.status_code == 404
        assert future_res.json() == missing_res.json()

        # 4. Assert none of future titles/URLs/slugs appear anywhere across student responses
        combined_payloads = json.dumps(
            {
                "dash": client.get(
                    "/api/v1/student/dashboard",
                    headers={"Authorization": f"Bearer {student_token}"},
                ).json(),
                "cal": cal_res.json(),
                "today": client.get(
                    "/api/v1/student/challenges/today",
                    headers={"Authorization": f"Bearer {student_token}"},
                ).json(),
                "all": client.get(
                    "/api/v1/student/challenges?page=1&page_size=50",
                    headers={"Authorization": f"Bearer {student_token}"},
                ).json(),
            }
        )
        for hidden in future_challenges:
            assert hidden.title not in combined_payloads
            assert hidden.leetcode_url not in combined_payloads
            assert hidden.slug not in combined_payloads

        # 5. Draft challenge on a current/past day also stays hidden from students
        day4 = db_session.get(Challenge, "dec-day-4")
        assert day4 is not None
        day4.schedule_status = "draft"
        db_session.commit()
        assert (
            client.get(
                "/api/v1/student/challenges/dec-day-4",
                headers={"Authorization": f"Bearer {student_token}"},
            ).status_code
            == 404
        )

        # 6. Admin endpoint CAN view all 30 challenges including future & draft
        admin_res = client.get(
            "/api/v1/admin/challenges?page=1&page_size=50",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert admin_res.status_code == 200
        assert admin_res.json()["data"]["total"] == 30


def test_ist_submission_window_exact_boundaries_and_utc_conversion(
    db_session: Session,
) -> None:
    seed_core_reference_data(db_session)
    db_session.commit()
    comp_settings = db_session.query(CompetitionSettings).one()
    target_day_date = datetime(2026, 12, 12, tzinfo=IST).date()

    # Exact IST points & equivalent UTC timestamps for Day 12
    allowed_instants = [
        datetime(2026, 12, 12, 0, 0, 0, tzinfo=IST),   # 2026-12-11 18:30:00 UTC
        datetime(2026, 12, 12, 8, 0, 0, tzinfo=IST),
        datetime(2026, 12, 12, 12, 0, 0, tzinfo=IST),  # 12:00 PM allowed
        datetime(2026, 12, 12, 18, 0, 0, tzinfo=IST),
        datetime(2026, 12, 12, 23, 59, 0, tzinfo=IST),
        datetime(2026, 12, 12, 23, 59, 59, tzinfo=IST),  # 2026-12-12 18:29:59 UTC
        datetime(2026, 12, 11, 18, 30, 0, tzinfo=timezone.utc),  # explicit UTC -> Dec 12 00:00 IST
        datetime(2026, 12, 12, 18, 29, 59, 999999, tzinfo=timezone.utc),  # explicit UTC -> 23:59:59.999999 IST
    ]
    for instant in allowed_instants:
        assert is_within_submission_window(instant, target_day_date) is True
        ctx = compute_competition_context(comp_settings, instant)
        assert ctx.status == "active"
        assert ctx.current_day == 12
        assert ctx.is_submission_window_open is True

    # Next day 12:00:00 AM IST (= 18:30:00 UTC on Dec 12) closes Dec 12 window
    next_midnight_ist = datetime(2026, 12, 13, 0, 0, 0, tzinfo=IST)
    next_midnight_utc = datetime(2026, 12, 12, 18, 30, 0, tzinfo=timezone.utc)
    assert is_within_submission_window(next_midnight_ist, target_day_date) is False
    assert is_within_submission_window(next_midnight_utc, target_day_date) is False
    ctx_next = compute_competition_context(comp_settings, next_midnight_ist)
    assert ctx_next.current_day == 13


def test_competition_lifecycle_states_and_today_challenge_edge_cases(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    db_session.commit()
    _, student_token = _create_student_and_login(client, db_session)

    # Before start (Nov 30, 2026 11:59:59 PM IST) -> upcoming, 0 visible challenges
    with freeze_clock(datetime(2026, 11, 30, 23, 59, 59, tzinfo=IST)):
        today_res = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert today_res.status_code == 200
        assert today_res.json()["data"]["available"] is False
        assert today_res.json()["data"]["reason_code"] == "competition_upcoming"
        assert today_res.json()["data"]["challenge"] is None

        list_res = client.get(
            "/api/v1/student/challenges",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert list_res.json()["data"]["total"] == 0
        assert (
            client.get(
                "/api/v1/student/challenges/dec-day-1",
                headers={"Authorization": f"Bearer {student_token}"},
            ).status_code
            == 404
        )

    # First day midnight (Dec 1, 2026 12:00:00 AM IST) -> active Day 1
    with freeze_clock(datetime(2026, 12, 1, 0, 0, 0, tzinfo=IST)):
        today_res = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert today_res.status_code == 200
        data = today_res.json()["data"]
        assert data["available"] is True
        assert data["current_day"] == 1
        assert data["challenge"]["id"] == "dec-day-1"
        assert data["can_submit"] is True
        assert data["window"]["is_open"] is True

    # Final competition day (Dec 30, 2026 11:59:59 PM IST) -> still active Day 30
    with freeze_clock(datetime(2026, 12, 30, 23, 59, 59, tzinfo=IST)):
        today_res = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        data = today_res.json()["data"]
        assert data["available"] is True
        assert data["current_day"] == 30
        assert data["challenge"]["id"] == "dec-day-30"
        assert data["can_submit"] is True

    # After competition end (Dec 31, 2026 12:00:00 AM IST) -> completed, archive visible, no submit
    with freeze_clock(datetime(2026, 12, 31, 0, 0, 0, tzinfo=IST)):
        today_res = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert today_res.json()["data"]["available"] is False
        assert today_res.json()["data"]["reason_code"] == "competition_completed"
        list_res = client.get(
            "/api/v1/student/challenges?page=1&page_size=50",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert list_res.json()["data"]["total"] == 30

    # Today's challenge unscheduled (draft) -> clean unavailable response
    day15 = db_session.get(Challenge, "dec-day-15")
    assert day15 is not None
    day15.schedule_status = "draft"
    db_session.commit()
    with freeze_clock(datetime(2026, 12, 15, 10, 0, 0, tzinfo=IST)):
        today_res = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert today_res.status_code == 200
        assert today_res.json()["data"]["available"] is False
        assert today_res.json()["data"]["reason_code"] == "challenge_not_scheduled"

    # Competition in setup mode -> treated as upcoming even inside Dec dates
    comp = db_session.query(CompetitionSettings).one()
    comp.event_status = "setup"
    db_session.commit()
    with freeze_clock(datetime(2026, 12, 10, 10, 0, 0, tzinfo=IST)):
        today_res = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert today_res.json()["data"]["competition_status"] == "upcoming"
        assert today_res.json()["data"]["challenge"] is None


def test_student_challenges_pagination_filtering_and_calendar_states(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    student, student_token = _create_student_and_login(client, db_session)

    # Seed past outcomes: Day 1 accepted, Day 2 pending, Day 3 rejected, Day 4 missed
    for day, sub_status, reason in [
        (1, "accepted", None),
        (2, "pending", None),
        (3, "rejected", "TLE on large inputs"),
    ]:
        db_session.add(
            Submission(
                student_id=student.id,
                challenge_id=f"dec-day-{day}",
                competition_day=day,
                leetcode_username=student.leetcode_username,
                submission_url=f"https://leetcode.com/problems/p/submissions/{5000 + day}/",
                leetcode_submission_id=str(5000 + day),
                status=sub_status,
                submitted_at=datetime(2026, 12, day, 9, 0, 0, tzinfo=IST),
                within_window=True,
                attempt_number=1,
                rejection_reason=reason,
            )
        )
    db_session.commit()

    with freeze_clock(datetime(2026, 12, 5, 11, 0, 0, tzinfo=IST)):
        cal = client.get(
            "/api/v1/student/calendar",
            headers={"Authorization": f"Bearer {student_token}"},
        ).json()["data"]["days"]
        by_day = {d["day_number"]: d for d in cal}
        assert by_day[1]["state"] == "Accepted"
        assert by_day[1]["solving_credit_earned"] is True
        assert by_day[2]["state"] == "Pending"
        assert by_day[2]["solving_credit_earned"] is False
        assert by_day[3]["state"] == "Rejected"
        assert by_day[4]["state"] == "Missed"
        assert by_day[5]["state"] == "Available"
        assert by_day[6]["state"] == "Upcoming"

        p1 = client.get(
            "/api/v1/student/challenges?page=1&page_size=2&order=asc",
            headers={"Authorization": f"Bearer {student_token}"},
        ).json()["data"]
        assert p1["total"] == 5
        assert p1["total_pages"] == 3
        assert [i["challenge"]["day_number"] for i in p1["items"]] == [1, 2]

        accepted_only = client.get(
            "/api/v1/student/challenges?status=Accepted",
            headers={"Authorization": f"Bearer {student_token}"},
        ).json()["data"]
        assert accepted_only["total"] == 1
        assert accepted_only["items"][0]["challenge"]["day_number"] == 1
