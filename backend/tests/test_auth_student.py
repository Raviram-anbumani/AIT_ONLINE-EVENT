"""Comprehensive tests for Student Authentication endpoints (Stage 3)."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.types import utcnow
from app.models.admin import Admin
from app.models.auth_session import AuthSession
from app.models.competition import CompetitionSettings
from app.models.student import Student


def _valid_register_payload(**overrides) -> dict:
    payload = {
        "name": "Priya Dharshini",
        "email": "priya@svce.ac.in",
        "reg_no": "2023CSE001",
        "department": "Computer Science & Engineering",
        "year": "III Year",
        "college": "SVCE",
        "leetcode_username": "priya_lc",
        "password": "StrongPass123!",
        "confirm_password": "StrongPass123!",
    }
    payload.update(overrides)
    return payload


def _create_student(
    db_session: Session,
    *,
    name: str = "Arjun Kumar",
    email: str = "arjun@svce.ac.in",
    reg_no: str = "2023CSE099",
    leetcode_username: str = "arjun_lc",
    password: str = "ValidPass123!",
    account_status: str = "active",
) -> Student:
    student = Student(
        name=name,
        reg_no=reg_no,
        email=email,
        college="SVCE",
        department="Computer Science & Engineering",
        year="III Year",
        leetcode_username=leetcode_username,
        password_hash=hash_password(password),
        account_status=account_status,
        is_demo=False,
    )
    db_session.add(student)
    db_session.commit()
    db_session.refresh(student)
    return student


def test_student_register_success_and_session_persisted(
    client: TestClient, db_session: Session
) -> None:
    response = client.post(
        "/api/v1/auth/student/register",
        json=_valid_register_payload(),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Student account registered successfully."

    student_data = body["data"]["student"]
    tokens = body["data"]["tokens"]

    assert student_data["email"] == "priya@svce.ac.in"
    assert student_data["reg_no"] == "2023CSE001"
    assert student_data["leetcode_username"] == "priya_lc"
    assert student_data["account_status"] == "active"
    assert "password_hash" not in student_data
    assert "password" not in student_data

    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["expires_in"] == 30 * 60
    assert tokens["refresh_expires_in"] == 30 * 86400
    assert response.cookies.get("dec_dash_student_refresh") == tokens["refresh_token"]

    raw_body = response.text
    assert "$argon2" not in raw_body
    assert "StrongPass123!" not in raw_body
    assert "refresh_token_hash" not in raw_body

    db_student = db_session.scalar(
        select(Student).where(Student.email == "priya@svce.ac.in")
    )
    assert db_student is not None
    assert db_student.password_hash.startswith("$argon2id$")

    session_row = db_session.get(AuthSession, tokens["session_id"])
    assert session_row is not None
    assert session_row.account_type == "student"
    assert session_row.student_id == db_student.id
    assert session_row.admin_id is None
    assert session_row.refresh_token_hash != tokens["refresh_token"]


def test_student_register_supports_frontend_aliases_and_optional_leetcode(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/auth/student/register",
        json={
            "full_name": "Karthik Raja",
            "email": "Karthik@SVCE.AC.IN",
            "regNo": "2023it045",
            "department": "Information Technology",
            "year": "II Year",
            "password": "StrongPass456!",
            "confirmPassword": "StrongPass456!",
        },
    )

    assert response.status_code == 201
    student_data = response.json()["data"]["student"]
    assert student_data["name"] == "Karthik Raja"
    assert student_data["email"] == "karthik@svce.ac.in"
    assert student_data["reg_no"] == "2023IT045"
    assert student_data["leetcode_username"] == ""


def test_student_register_duplicate_email_rejected(
    client: TestClient, db_session: Session
) -> None:
    _create_student(db_session, email="priya@svce.ac.in", reg_no="2023CSE001")

    response = client.post(
        "/api/v1/auth/student/register",
        json=_valid_register_payload(email="PRIYA@SVCE.AC.IN", reg_no="2023CSE777"),
    )

    assert response.status_code == 409
    assert response.json()["success"] is False


def test_student_register_duplicate_reg_no_rejected(
    client: TestClient, db_session: Session
) -> None:
    _create_student(db_session, email="other@svce.ac.in", reg_no="2023CSE001")

    response = client.post(
        "/api/v1/auth/student/register",
        json=_valid_register_payload(reg_no="2023cse001"),
    )

    assert response.status_code == 409
    assert response.json()["success"] is False


def test_student_register_password_mismatch_rejected_without_echoing_secret(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/auth/student/register",
        json=_valid_register_payload(confirm_password="DifferentPass123!"),
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert "StrongPass123!" not in response.text
    assert "DifferentPass123!" not in response.text


def test_student_register_weak_passwords_rejected(client: TestClient) -> None:
    weak_candidates = [
        "short1",
        "onlyletters",
        "12345678",
        "password123",
        " LeadingSpace1",
    ]
    for bad_password in weak_candidates:
        response = client.post(
            "/api/v1/auth/student/register",
            json=_valid_register_payload(
                password=bad_password,
                confirm_password=bad_password,
            ),
        )
        assert response.status_code == 422
        assert response.json()["success"] is False
        assert bad_password.strip() not in response.text


def test_student_register_privilege_escalation_fields_rejected(
    client: TestClient, db_session: Session
) -> None:
    for payload_override in [
        {"role": "super_admin"},
        {"account_status": "suspended"},
        {"is_admin": True},
    ]:
        response = client.post(
            "/api/v1/auth/student/register",
            json=_valid_register_payload(**payload_override),
        )
        assert response.status_code == 422
        assert response.json()["success"] is False

    assert db_session.scalar(select(func.count(Admin.id))) == 0


def test_student_register_blocked_when_registration_disabled(
    client: TestClient, db_session: Session
) -> None:
    from datetime import date, time

    db_session.add(
        CompetitionSettings(
            competition_name="Dec&Dash 2026",
            tagline="30 Days. 30 Problems. Endless Progress.",
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 30),
            conclusion_date=date(2026, 12, 31),
            winner_announcement_period="First week of January 2027",
            timezone="Asia/Kolkata",
            submission_window_start=time(0, 0, 0),
            submission_window_end=time(23, 59, 59),
            registration_enabled=False,
            event_status="active",
            allow_admin_point_adjustments=True,
        )
    )
    db_session.commit()

    response = client.post(
        "/api/v1/auth/student/register",
        json=_valid_register_payload(),
    )

    assert response.status_code == 403
    assert response.json()["success"] is False


def test_student_login_success_via_email_and_reg_no_and_remember_ttl(
    client: TestClient, db_session: Session
) -> None:
    _create_student(db_session)

    res_email = client.post(
        "/api/v1/auth/student/login",
        json={
            "email": "ARJUN@svce.ac.in",
            "password": "ValidPass123!",
            "remember": False,
        },
    )
    assert res_email.status_code == 200
    body_email = res_email.json()
    assert body_email["success"] is True
    assert body_email["data"]["student"]["email"] == "arjun@svce.ac.in"
    assert body_email["data"]["tokens"]["refresh_expires_in"] == 14 * 86400
    assert "$argon2" not in res_email.text

    res_reg = client.post(
        "/api/v1/auth/student/login",
        json={
            "identifier": "2023cse099",
            "password": "ValidPass123!",
            "remember": True,
        },
    )
    assert res_reg.status_code == 200
    assert res_reg.json()["data"]["tokens"]["refresh_expires_in"] == 30 * 86400


def test_student_login_wrong_password_or_unknown_email_generic_401(
    client: TestClient, db_session: Session
) -> None:
    _create_student(db_session)

    bad_pw = client.post(
        "/api/v1/auth/student/login",
        json={"email": "arjun@svce.ac.in", "password": "WrongPassword123!"},
    )
    unknown = client.post(
        "/api/v1/auth/student/login",
        json={"email": "missing@svce.ac.in", "password": "WrongPassword123!"},
    )

    assert bad_pw.status_code == 401
    assert unknown.status_code == 401
    assert bad_pw.json() == unknown.json()
    assert bad_pw.json()["success"] is False


def test_suspended_student_login_and_me_rejected_403(
    client: TestClient, db_session: Session
) -> None:
    student = _create_student(db_session, account_status="active")

    login_res = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    )
    assert login_res.status_code == 200
    access_token = login_res.json()["data"]["tokens"]["access_token"]

    student.account_status = "suspended"
    student.updated_at = utcnow()
    db_session.commit()

    suspended_login = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    )
    assert suspended_login.status_code == 403
    assert suspended_login.json()["success"] is False

    suspended_me = client.get(
        "/api/v1/auth/student/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert suspended_me.status_code == 403
    assert suspended_me.json()["success"] is False


def test_student_me_authenticated_and_unauthenticated(
    client: TestClient, db_session: Session
) -> None:
    _create_student(db_session)

    unauth_res = client.get("/api/v1/auth/student/me")
    assert unauth_res.status_code == 401
    assert unauth_res.json()["success"] is False

    login_res = client.post(
        "/api/v1/auth/student/login",
        json={"email": "arjun@svce.ac.in", "password": "ValidPass123!"},
    )
    access_token = login_res.json()["data"]["tokens"]["access_token"]

    me_res = client.get(
        "/api/v1/auth/student/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_res.status_code == 200
    me_body = me_res.json()
    assert me_body["success"] is True
    assert me_body["data"]["student"]["email"] == "arjun@svce.ac.in"
    assert "$argon2" not in me_res.text
    assert "refresh_token_hash" not in me_res.text


def test_student_register_rejects_non_svce_domain(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/student/register",
        json=_valid_register_payload(
            email="student@gmail.com",
            reg_no="2127240801099",
        ),
    )
    assert response.status_code == 422
    assert "svce.ac.in" in response.text.lower()
