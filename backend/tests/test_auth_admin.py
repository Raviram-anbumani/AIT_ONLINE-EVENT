"""Comprehensive tests for Admin Authentication and Student/Admin separation (Stage 3)."""

from datetime import date, time

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac import ALL_PERMISSIONS, BASE_ADMIN_PERMISSIONS, Permission
from app.core.security import hash_password
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.competition import CompetitionSettings
from app.models.student import Student


def _create_admin(
    db_session: Session,
    *,
    name: str = "Lead Organizer",
    email: str = "superadmin@decanddash.in",
    password: str = "AdminPass123!",
    role: str = "super_admin",
    is_active: bool = True,
) -> Admin:
    admin = Admin(
        name=name,
        email=email,
        password_hash=hash_password(password),
        role=role,
        title="President" if role == "super_admin" else "Coordinator",
        department="CSE",
        is_active=is_active,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


def _create_student(
    db_session: Session,
    *,
    email: str = "student@svce.ac.in",
    reg_no: str = "2023CSE500",
    password: str = "StudentPass123!",
) -> Student:
    student = Student(
        name="Student Tester",
        reg_no=reg_no,
        email=email,
        college="SVCE",
        department="CSE",
        year="III Year",
        leetcode_username="student_tester",
        password_hash=hash_password(password),
        account_status="active",
        is_demo=False,
    )
    db_session.add(student)
    db_session.commit()
    db_session.refresh(student)
    return student


def test_super_admin_login_succeeds_and_records_audit_log(
    client: TestClient, db_session: Session
) -> None:
    admin = _create_admin(db_session, role="super_admin")

    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "SUPERADMIN@decanddash.in", "password": "AdminPass123!"},
    )

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["admin"]["id"] == admin.id
    assert body["data"]["admin"]["role"] == "super_admin"
    assert set(body["data"]["permissions"]) == set(ALL_PERMISSIONS)
    assert res.cookies.get("dec_dash_admin_refresh") == body["data"]["tokens"]["refresh_token"]
    assert "$argon2" not in res.text
    assert "refresh_token_hash" not in res.text
    assert "AdminPass123!" not in res.text

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.admin_id == admin.id,
            AuditLog.action == "ADMIN_LOGIN",
        )
    )
    assert audit is not None
    assert audit.affected_record == admin.email


def test_club_admin_login_computes_server_permissions(
    client: TestClient, db_session: Session
) -> None:
    _create_admin(
        db_session,
        name="Club Coordinator",
        email="clubadmin@decanddash.in",
        role="admin",
    )

    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "clubadmin@decanddash.in", "password": "AdminPass123!"},
    )

    assert res.status_code == 200
    body = res.json()
    assert body["data"]["admin"]["role"] == "admin"
    assert set(body["data"]["permissions"]) == set(BASE_ADMIN_PERMISSIONS)
    assert Permission.MANAGE_ADMIN_ACCOUNTS.value not in body["data"]["permissions"]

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
            registration_enabled=True,
            event_status="active",
            allow_admin_point_adjustments=True,
        )
    )
    db_session.commit()

    me_res = client.get(
        "/api/v1/auth/admin/me",
        headers={"Authorization": f"Bearer {body['data']['tokens']['access_token']}"},
    )
    assert me_res.status_code == 200
    assert (
        Permission.PERFORM_POINT_ADJUSTMENTS.value
        in me_res.json()["data"]["permissions"]
    )


def test_admin_login_incorrect_credentials_generic_401(
    client: TestClient, db_session: Session
) -> None:
    _create_admin(db_session)

    wrong_pw = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "superadmin@decanddash.in", "password": "WrongPassword123!"},
    )
    unknown = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "nobody@decanddash.in", "password": "WrongPassword123!"},
    )

    assert wrong_pw.status_code == 401
    assert unknown.status_code == 401
    assert wrong_pw.json() == unknown.json()
    assert wrong_pw.json()["success"] is False


def test_inactive_admin_rejected_on_login_me_and_refresh(
    client: TestClient, db_session: Session
) -> None:
    admin = _create_admin(db_session, is_active=True)
    login_res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": admin.email, "password": "AdminPass123!"},
    )
    assert login_res.status_code == 200
    tokens = login_res.json()["data"]["tokens"]

    admin.is_active = False
    db_session.commit()

    assert (
        client.post(
            "/api/v1/auth/admin/login",
            json={"email": admin.email, "password": "AdminPass123!"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/auth/admin/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        ).status_code
        == 403
    )


def test_student_tokens_cannot_access_admin_endpoints(
    client: TestClient, db_session: Session
) -> None:
    student = _create_student(db_session)
    login_res = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "StudentPass123!"},
    )
    student_tokens = login_res.json()["data"]["tokens"]

    for path in (
        "/api/v1/auth/admin/me",
        "/api/v1/auth/admin/rbac/admin-check",
        "/api/v1/auth/admin/rbac/super-admin-check",
        "/api/v1/auth/admin/rbac/permission-adjustments-check",
    ):
        res = client.get(
            path,
            headers={"Authorization": f"Bearer {student_tokens['access_token']}"},
        )
        assert res.status_code == 401
        assert res.json()["success"] is False

    cross_refresh = client.post(
        "/api/v1/auth/admin/refresh",
        json={"refresh_token": student_tokens["refresh_token"]},
    )
    assert cross_refresh.status_code == 401


def test_admin_tokens_cannot_access_student_endpoints(
    client: TestClient, db_session: Session
) -> None:
    admin = _create_admin(db_session)
    login_res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": admin.email, "password": "AdminPass123!"},
    )
    admin_tokens = login_res.json()["data"]["tokens"]

    student_me = client.get(
        "/api/v1/auth/student/me",
        headers={"Authorization": f"Bearer {admin_tokens['access_token']}"},
    )
    assert student_me.status_code == 401
    assert student_me.json()["success"] is False

    cross_refresh = client.post(
        "/api/v1/auth/student/refresh",
        json={"refresh_token": admin_tokens["refresh_token"]},
    )
    assert cross_refresh.status_code == 401


def test_admin_cannot_login_as_student_and_admin_me_unauthenticated(
    client: TestClient, db_session: Session
) -> None:
    _create_admin(db_session, email="shared@decanddash.in")

    student_login = client.post(
        "/api/v1/auth/student/login",
        json={"email": "shared@decanddash.in", "password": "AdminPass123!"},
    )
    assert student_login.status_code == 401

    assert client.get("/api/v1/auth/admin/me").status_code == 401


def test_admin_logout_records_audit_log_and_revokes_session(
    client: TestClient, db_session: Session
) -> None:
    admin = _create_admin(db_session)
    login_res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": admin.email, "password": "AdminPass123!"},
    )
    tokens = login_res.json()["data"]["tokens"]

    logout_res = client.post(
        "/api/v1/auth/admin/logout",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert logout_res.status_code == 200
    assert logout_res.json()["success"] is True

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.admin_id == admin.id,
            AuditLog.action == "ADMIN_LOGOUT",
        )
    )
    assert audit is not None

    assert (
        client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        ).status_code
        == 401
    )
