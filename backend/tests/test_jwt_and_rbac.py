"""Comprehensive tests for JWT security, refresh rotation, reuse detection, sessions & RBAC (Stage 3)."""

from datetime import date, time, timedelta
import uuid

from fastapi.testclient import TestClient
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    AUDIENCE_BY_CONTEXT,
    JWT_ISSUER,
    create_access_token,
    decode_access_token,
    hash_password,
)
from app.db.types import utcnow
from app.models.admin import Admin
from app.models.auth_session import AuthSession
from app.models.competition import CompetitionSettings
from app.models.student import Student


def _seed_student(db_session: Session, email: str = "jwtstudent@svce.ac.in") -> Student:
    student = Student(
        name="JWT Student",
        reg_no="2023CSE701",
        email=email,
        college="SVCE",
        department="CSE",
        year="III Year",
        leetcode_username="jwt_student",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add(student)
    db_session.commit()
    db_session.refresh(student)
    return student


def _seed_admin(
    db_session: Session,
    *,
    email: str = "club@decanddash.in",
    role: str = "admin",
) -> Admin:
    admin = Admin(
        name="RBAC Admin",
        email=email,
        password_hash=hash_password("AdminPass123!"),
        role=role,
        title="Coordinator",
        department="CSE",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


def _seed_comp_settings(
    db_session: Session,
    *,
    allow_admin_point_adjustments: bool,
) -> CompetitionSettings:
    existing = db_session.scalar(select(CompetitionSettings).limit(1))
    if existing is not None:
        existing.allow_admin_point_adjustments = allow_admin_point_adjustments
        db_session.commit()
        db_session.refresh(existing)
        return existing

    comp = CompetitionSettings(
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
        allow_admin_point_adjustments=allow_admin_point_adjustments,
    )
    db_session.add(comp)
    db_session.commit()
    db_session.refresh(comp)
    return comp


def test_access_token_claims_and_context_bound_decoding(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    student = _seed_student(db_session)
    login_res = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    )
    access_token = login_res.json()["data"]["tokens"]["access_token"]

    claims = decode_access_token(
        access_token,
        expected_account_type="student",
        settings=test_settings,
    )
    assert claims["sub"] == student.id
    assert claims["acct"] == "student"
    assert claims["role"] == "student"
    assert claims["iss"] == JWT_ISSUER
    assert claims["aud"] == AUDIENCE_BY_CONTEXT["student"]
    assert "fam" in claims
    assert "jti" in claims


def test_expired_access_token_rejected(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    student = _seed_student(db_session)
    admin = _seed_admin(db_session, role="super_admin")

    student_login = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    ).json()["data"]["tokens"]
    admin_login = client.post(
        "/api/v1/auth/admin/login",
        json={"email": admin.email, "password": "AdminPass123!"},
    ).json()["data"]["tokens"]

    student_claims = decode_access_token(
        student_login["access_token"],
        expected_account_type="student",
        settings=test_settings,
    )
    admin_claims = decode_access_token(
        admin_login["access_token"],
        expected_account_type="admin",
        settings=test_settings,
    )

    expired_student, _ = create_access_token(
        subject_id=student.id,
        account_type="student",
        role="student",
        family_id=student_claims["fam"],
        settings=test_settings,
        expires_delta=timedelta(seconds=-10),
    )
    expired_admin, _ = create_access_token(
        subject_id=admin.id,
        account_type="admin",
        role="super_admin",
        family_id=admin_claims["fam"],
        settings=test_settings,
        expires_delta=timedelta(seconds=-10),
    )

    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {expired_student}"},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {expired_admin}"},
        ).status_code
        == 401
    )


def test_tampered_raw_secret_or_missing_fam_token_rejected(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    student = _seed_student(db_session)
    login_res = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    )
    access_token = login_res.json()["data"]["tokens"]["access_token"]

    header, payload, signature = access_token.split(".")
    tampered_sig = f"{header}.{payload}.{signature[:-4]}AAAA"
    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {tampered_sig}"},
        ).status_code
        == 401
    )

    now = utcnow()
    forged_raw_secret = jwt.encode(
        {
            "sub": student.id,
            "acct": "student",
            "role": "student",
            "iss": JWT_ISSUER,
            "aud": AUDIENCE_BY_CONTEXT["student"],
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=15)).timestamp()),
            "jti": str(uuid.uuid4()),
            "fam": str(uuid.uuid4()),
        },
        test_settings.JWT_SECRET_KEY,
        algorithm=test_settings.JWT_ALGORITHM,
    )
    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {forged_raw_secret}"},
        ).status_code
        == 401
    )

    missing_fam, _ = create_access_token(
        subject_id=student.id,
        account_type="student",
        role="student",
        family_id=None,
        settings=test_settings,
    )
    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {missing_fam}"},
        ).status_code
        == 401
    )


def test_refresh_token_rotation_for_student_and_admin_via_body_and_cookie(
    client: TestClient, db_session: Session
) -> None:
    student = _seed_student(db_session)
    admin = _seed_admin(db_session, role="admin")

    # Student rotation via JSON body
    s_login = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    ).json()["data"]["tokens"]

    client.cookies.clear()
    s_refresh = client.post(
        "/api/v1/auth/student/refresh",
        json={"refresh_token": s_login["refresh_token"]},
    )
    assert s_refresh.status_code == 200
    s_tokens_2 = s_refresh.json()["data"]["tokens"]
    assert s_tokens_2["refresh_token"] != s_login["refresh_token"]
    assert s_tokens_2["session_id"] != s_login["session_id"]

    old_session = db_session.get(AuthSession, s_login["session_id"])
    new_session = db_session.get(AuthSession, s_tokens_2["session_id"])
    assert old_session is not None and new_session is not None
    assert old_session.rotated_at is not None
    assert new_session.parent_session_id == old_session.id
    assert new_session.family_id == old_session.family_id

    # Admin rotation via HttpOnly cookie + CSRF origin guard
    a_login = client.post(
        "/api/v1/auth/admin/login",
        json={"email": admin.email, "password": "AdminPass123!"},
    ).json()["data"]["tokens"]

    client.cookies.clear()
    client.cookies.set("dec_dash_admin_refresh", a_login["refresh_token"])

    evil_origin = client.post(
        "/api/v1/auth/admin/refresh",
        headers={"Origin": "https://evil.example"},
    )
    assert evil_origin.status_code == 403

    a_refresh = client.post(
        "/api/v1/auth/admin/refresh",
        headers={"Origin": "http://localhost:5173"},
    )
    assert a_refresh.status_code == 200
    a_tokens_2 = a_refresh.json()["data"]["tokens"]
    assert a_tokens_2["refresh_token"] != a_login["refresh_token"]


def test_refresh_token_reuse_detection_revokes_entire_family(
    client: TestClient, db_session: Session
) -> None:
    student = _seed_student(db_session)
    login_tokens = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    ).json()["data"]["tokens"]
    r1 = login_tokens["refresh_token"]

    rotate_1 = client.post(
        "/api/v1/auth/student/refresh",
        json={"refresh_token": r1},
    )
    assert rotate_1.status_code == 200
    tokens_2 = rotate_1.json()["data"]["tokens"]
    r2 = tokens_2["refresh_token"]
    access_2 = tokens_2["access_token"]

    # Replay R1 -> triggers compromise revocation across entire family
    replay = client.post(
        "/api/v1/auth/student/refresh",
        json={"refresh_token": r1},
    )
    assert replay.status_code == 401
    assert replay.json()["success"] is False

    s1 = db_session.get(AuthSession, login_tokens["session_id"])
    s2 = db_session.get(AuthSession, tokens_2["session_id"])
    db_session.refresh(s1)
    db_session.refresh(s2)
    assert s1.revoked_at is not None
    assert s2.revoked_at is not None
    assert s2.revoked_reason == "refresh_token_reuse_detected"

    # R2 and access_2 from the same family are now locked out
    assert (
        client.post(
            "/api/v1/auth/student/refresh",
            json={"refresh_token": r2},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {access_2}"},
        ).status_code
        == 401
    )


def test_logout_revokes_session_and_prevents_reuse(
    client: TestClient, db_session: Session
) -> None:
    student = _seed_student(db_session)
    tokens = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    ).json()["data"]["tokens"]

    logout_res = client.post(
        "/api/v1/auth/student/logout",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert logout_res.status_code == 200
    assert logout_res.json()["success"] is True

    session_row = db_session.get(AuthSession, tokens["session_id"])
    db_session.refresh(session_row)
    assert session_row.revoked_at is not None
    assert session_row.revoked_reason == "user_logout"

    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/student/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/student/logout",
            json={"refresh_token": tokens["refresh_token"]},
        ).status_code
        == 401
    )


def test_expired_refresh_token_rejected_and_marked_expired(
    client: TestClient, db_session: Session
) -> None:
    student = _seed_student(db_session)
    tokens = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    ).json()["data"]["tokens"]

    session_row = db_session.get(AuthSession, tokens["session_id"])
    assert session_row is not None
    session_row.expires_at = utcnow() - timedelta(minutes=5)
    db_session.commit()

    res = client.post(
        "/api/v1/auth/student/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert res.status_code == 401
    db_session.refresh(session_row)
    assert session_row.revoked_reason == "expired"


def test_multiple_device_sessions_isolated_across_logout(
    client: TestClient, db_session: Session
) -> None:
    student = _seed_student(db_session)

    device_1 = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
        headers={"User-Agent": "LaptopBrowser/1.0"},
    ).json()["data"]["tokens"]

    device_2 = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
        headers={"User-Agent": "MobileApp/1.0"},
    ).json()["data"]["tokens"]

    assert (
        client.post(
            "/api/v1/auth/student/logout",
            headers={"Authorization": f"Bearer {device_1['access_token']}"},
            json={"refresh_token": device_1["refresh_token"]},
        ).status_code
        == 200
    )

    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {device_1['access_token']}"},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/auth/student/me",
            headers={"Authorization": f"Bearer {device_2['access_token']}"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/student/refresh",
            json={"refresh_token": device_2["refresh_token"]},
        ).status_code
        == 200
    )


def test_rbac_role_and_permission_enforcement(
    client: TestClient, db_session: Session
) -> None:
    student = _seed_student(db_session)
    super_admin = _seed_admin(
        db_session, email="super@decanddash.in", role="super_admin"
    )
    club_admin = _seed_admin(db_session, email="club@decanddash.in", role="admin")

    student_token = client.post(
        "/api/v1/auth/student/login",
        json={"email": student.email, "password": "ValidPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    super_token = client.post(
        "/api/v1/auth/admin/login",
        json={"email": super_admin.email, "password": "AdminPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    club_token = client.post(
        "/api/v1/auth/admin/login",
        json={"email": club_admin.email, "password": "AdminPass123!"},
    ).json()["data"]["tokens"]["access_token"]

    rbac_paths = (
        "/api/v1/auth/admin/rbac/admin-check",
        "/api/v1/auth/admin/rbac/super-admin-check",
        "/api/v1/auth/admin/rbac/permission-adjustments-check",
    )

    for path in rbac_paths:
        assert client.get(path).status_code == 401
        assert (
            client.get(
                path, headers={"Authorization": f"Bearer {student_token}"}
            ).status_code
            == 401
        )
        assert (
            client.get(
                path, headers={"Authorization": f"Bearer {super_token}"}
            ).status_code
            == 200
        )

    # Club Admin with allow_admin_point_adjustments=False
    _seed_comp_settings(db_session, allow_admin_point_adjustments=False)
    assert (
        client.get(
            "/api/v1/auth/admin/rbac/admin-check",
            headers={"Authorization": f"Bearer {club_token}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/auth/admin/rbac/super-admin-check",
            headers={"Authorization": f"Bearer {club_token}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/auth/admin/rbac/permission-adjustments-check",
            headers={"Authorization": f"Bearer {club_token}"},
        ).status_code
        == 403
    )

    # DB toggle takes effect immediately on backend RBAC checks without re-login
    _seed_comp_settings(db_session, allow_admin_point_adjustments=True)
    assert (
        client.get(
            "/api/v1/auth/admin/rbac/permission-adjustments-check",
            headers={"Authorization": f"Bearer {club_token}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/auth/admin/rbac/super-admin-check",
            headers={"Authorization": f"Bearer {club_token}"},
        ).status_code
        == 403
    )


def test_auth_login_rate_limiting_returns_429(client: TestClient) -> None:
    for idx in range(25):
        res = client.post(
            "/api/v1/auth/student/login",
            json={"email": f"user{idx}@svce.ac.in", "password": "BadPassword1!"},
        )
        assert res.status_code == 401

    throttled = client.post(
        "/api/v1/auth/student/login",
        json={"email": "user26@svce.ac.in", "password": "BadPassword1!"},
    )
    assert throttled.status_code == 429
    assert throttled.json()["success"] is False
