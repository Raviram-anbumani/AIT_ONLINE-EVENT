"""Stage 4 tests: Idempotent & concurrency-safe Daily Login tracking."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.dependencies import get_authoritative_now
from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.main import app
from app.models.daily_login import DailyLogin
from app.models.point_transaction import PointTransaction
from app.models.student import Student
from app.schemas.auth import StudentLoginRequest
from app.services.auth_service import login_student
from app.services.daily_login_service import record_daily_login_for_student
from tests.test_student_competition import freeze_clock


def _seed_student_and_token(
    client: TestClient,
    db_session: Session,
    *,
    student_id: str,
    email: str,
    reg_no: str,
) -> tuple[Student, str]:
    student = Student(
        id=student_id,
        name=f"Student {reg_no}",
        reg_no=reg_no,
        email=email,
        college="SVCE",
        department="IT",
        year="III Year",
        leetcode_username=f"lc_{reg_no.lower()}",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add(student)
    db_session.commit()
    login_res = client.post(
        "/api/v1/auth/student/login",
        json={"email": email, "password": "ValidPass123!"},
    )
    assert login_res.status_code == 200
    return student, login_res.json()["data"]["tokens"]["access_token"]


def test_daily_login_idempotent_across_days_and_students_without_awarding_points(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    student_a, token_a = _seed_student_and_token(
        client, db_session, student_id="stu-dl-a", email="dla@svce.ac.in", reg_no="2023IT001"
    )
    student_b, token_b = _seed_student_and_token(
        client, db_session, student_id="stu-dl-b", email="dlb@svce.ac.in", reg_no="2023IT002"
    )

    # Unauthenticated rejected
    assert client.post("/api/v1/student/daily-login").status_code == 401

    # Outside active competition rejected
    with freeze_clock(datetime(2026, 11, 30, 10, 0, 0, tzinfo=IST)):
        pre_res = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert pre_res.status_code == 400

    # Day 4 first call creates record; repeated call on Day 4 does not duplicate
    with freeze_clock(datetime(2026, 12, 4, 8, 15, 0, tzinfo=IST)):
        first = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert first.status_code == 200
        d1 = first.json()["data"]
        assert d1["newly_recorded"] is True
        assert d1["already_recorded"] is False
        assert d1["competition_day"] == 4
        assert d1["competition_date"] == "2026-12-04"
        assert d1["awarded_points"] == 2

        second = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert second.status_code == 200
        d2 = second.json()["data"]
        assert d2["newly_recorded"] is False
        assert d2["already_recorded"] is True
        assert d2["awarded_points"] == 2

        # Different student gets independent record for Day 4
        other = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert other.status_code == 200
        assert other.json()["data"]["newly_recorded"] is True

    # Day 5 (and late IST / early UTC rollover check: Dec 5 23:45 IST = Dec 5 18:15 UTC)
    with freeze_clock(datetime(2026, 12, 5, 23, 45, 0, tzinfo=IST)):
        day5 = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert day5.status_code == 200
        assert day5.json()["data"]["newly_recorded"] is True
        assert day5.json()["data"]["competition_day"] == 5

    assert (
        db_session.scalar(
            select(func.count(DailyLogin.id)).where(DailyLogin.student_id == student_a.id)
        )
        == 2
    )
    assert (
        db_session.scalar(
            select(func.count(DailyLogin.id)).where(DailyLogin.student_id == student_b.id)
        )
        == 1
    )
    # One PointTransaction (+2 login points) created per distinct (student, day) record
    assert db_session.scalar(select(func.count(PointTransaction.id))) == 3
    assert (
        db_session.scalar(
            select(func.sum(PointTransaction.points)).where(
                PointTransaction.student_id == student_a.id
            )
        )
        == 4
    )


def test_daily_login_concurrent_requests_create_single_row(
    migrated_engine, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    student = Student(
        id="stu-dl-race",
        name="Race Tester",
        reg_no="2023IT099",
        email="dlrace@svce.ac.in",
        college="SVCE",
        department="IT",
        year="III Year",
        leetcode_username="dl_race",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add(student)
    db_session.commit()

    SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=migrated_engine,
        expire_on_commit=False,
    )
    now_utc = datetime(2026, 12, 7, 9, 0, 0, tzinfo=IST).astimezone(timezone.utc)

    def _worker(_idx: int) -> bool:
        sess = SessionLocal()
        try:
            stu = sess.get(Student, "stu-dl-race")
            res = record_daily_login_for_student(sess, student=stu, now_utc=now_utc, commit=True)
            return res.newly_recorded
        finally:
            sess.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_worker, range(6)))

    assert results.count(True) == 1
    assert results.count(False) == 5
    assert (
        db_session.scalar(
            select(func.count(DailyLogin.id)).where(
                DailyLogin.student_id == "stu-dl-race",
                DailyLogin.competition_day == 7,
            )
        )
        == 1
    )


def test_auth_login_integration_does_not_duplicate_daily_login(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    seed_core_reference_data(db_session)
    student, token = _seed_student_and_token(
        client, db_session, student_id="stu-dl-auth", email="dlauth@svce.ac.in", reg_no="2023IT050"
    )
    day_now = datetime(2026, 12, 8, 10, 0, 0, tzinfo=IST)

    # Simulate auth service login configured to record daily login atomically
    login_student(
        db_session,
        payload=StudentLoginRequest(email=student.email, password="ValidPass123!"),
        settings=test_settings,
        now_utc=day_now,
        track_daily_login=True,
    )

    with freeze_clock(day_now):
        res = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        assert res.json()["data"]["newly_recorded"] is False
        assert res.json()["data"]["already_recorded"] is True

    assert (
        db_session.scalar(
            select(func.count(DailyLogin.id)).where(
                DailyLogin.student_id == student.id,
                DailyLogin.competition_day == 8,
            )
        )
        == 1
    )
