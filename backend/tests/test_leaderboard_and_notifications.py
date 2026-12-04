from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.time_ist import IST
from app.models.achievement import StudentAchievement
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.leaderboard_snapshot import LeaderboardSnapshot
from app.models.notification import Notification
from app.models.student import Student
from app.models.submission import Submission
from app.db.seed import seed_core_reference_data
from tests.test_student_competition import freeze_clock


def _create_student(
    client: TestClient,
    db: Session,
    *,
    student_id: str,
    name: str,
    reg_no: str,
    email: str,
    department: str = "Computer Science",
    year: str = "Third Year",
    account_status: str = "active",
) -> tuple[Student, str | None]:
    stu = Student(
        id=student_id,
        name=name,
        reg_no=reg_no,
        email=email,
        college="SVCE",
        department=department,
        year=year,
        leetcode_username=f"lc_{student_id}",
        password_hash=hash_password("ValidPass123!"),
        account_status=account_status,
        is_demo=False,
    )
    db.add(stu)
    db.commit()
    if account_status != "active":
        return stu, None
    res = client.post(
        "/api/v1/auth/student/login",
        json={"email": email, "password": "ValidPass123!"},
    )
    assert res.status_code == 200
    return stu, res.json()["data"]["tokens"]["access_token"]


def _create_admin(
    client: TestClient,
    db: Session,
    *,
    admin_id: str,
    email: str,
    role: str = "super_admin",
) -> tuple[Admin, str]:
    adm = Admin(
        id=admin_id,
        name=f"Admin {role}",
        email=email,
        password_hash=hash_password("AdminPass123!"),
        role=role,
        title="Lead",
        department="CSE",
        is_active=True,
    )
    db.add(adm)
    db.commit()
    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": email, "password": "AdminPass123!"},
    )
    assert res.status_code == 200
    return adm, res.json()["data"]["tokens"]["access_token"]


def test_leaderboard_tie_breaking_filtering_and_dashboard_rank(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _, s1_token = _create_student(
        client,
        db_session,
        student_id="stu-lb-1",
        name="Alpha",
        reg_no="2023LB001",
        email="alpha@svce.ac.in",
        department="Computer Science",
    )
    _, s2_token = _create_student(
        client,
        db_session,
        student_id="stu-lb-2",
        name="Beta",
        reg_no="2023LB002",
        email="beta@svce.ac.in",
        department="Information Technology",
    )
    _, _ = _create_student(
        client,
        db_session,
        student_id="stu-lb-3",
        name="Gamma Suspended",
        reg_no="2023LB003",
        email="gamma@svce.ac.in",
        account_status="suspended",
    )
    _, admin_token = _create_admin(
        client, db_session, admin_id="adm-lb-1", email="admlb@decanddash.in"
    )

    # Both Alpha and Beta solve Day 1 (Medium = 20 pts)
    # Alpha submits at 09:00 IST (+15 time bonus = 35 pts)
    # Beta submits at 10:00 IST (+14 time bonus = 34 pts)
    t_alpha = datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)
    with freeze_clock(t_alpha):
        r = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {s1_token}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/submissions/detail/700001/",
            },
        )
        assert r.status_code == 201
        sub1_id = r.json()["data"]["id"]

    t_beta = datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST)
    with freeze_clock(t_beta):
        r = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {s2_token}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/submissions/detail/700002/",
            },
        )
        assert r.status_code == 201
        sub2_id = r.json()["data"]["id"]

    with freeze_clock(datetime(2026, 12, 1, 12, 0, 0, tzinfo=IST)):
        assert (
            client.post(
                f"/api/v1/admin/submissions/{sub1_id}/accept",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={},
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/admin/submissions/{sub2_id}/accept",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={},
            ).status_code
            == 200
        )

        # Student leaderboard excludes suspended student
        lb = client.get(
            "/api/v1/student/leaderboard",
            headers={"Authorization": f"Bearer {s2_token}"},
        )
        assert lb.status_code == 200
        data = lb.json()["data"]
        assert data["total"] == 2
        assert [item["name"] for item in data["items"]] == ["Alpha", "Beta"]
        assert data["items"][0]["rank"] == 1
        assert data["items"][0]["total_points"] == 20
        assert data["items"][1]["rank"] == 2
        assert data["items"][1]["total_points"] == 20
        assert data["current_user_entry"]["student_id"] == "stu-lb-2"
        assert data["current_user_entry"]["rank"] == 2

        # Filtering by department preserves global rank (#2 for Beta)
        lb_dept = client.get(
            "/api/v1/student/leaderboard?department=Information+Technology",
            headers={"Authorization": f"Bearer {s2_token}"},
        )
        assert lb_dept.status_code == 200
        assert lb_dept.json()["data"]["items"][0]["rank"] == 2

        # Student dashboard includes current_rank and total_participants
        dash = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {s1_token}"},
        ).json()["data"]
        assert dash["current_rank"] == 1
        assert dash["total_participants"] == 2

        # Admin leaderboard includes suspended student
        adm_lb = client.get(
            "/api/v1/admin/leaderboard",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert adm_lb.status_code == 200
        assert adm_lb.json()["data"]["total"] == 3


def test_admin_leaderboard_freeze_and_competition_settings_rbac(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _, stu_token = _create_student(
        client,
        db_session,
        student_id="stu-frz-1",
        name="Freeze Student",
        reg_no="2023FRZ01",
        email="frz@svce.ac.in",
    )
    _, club_token = _create_admin(
        client,
        db_session,
        admin_id="adm-frz-club",
        email="clubfrz@decanddash.in",
        role="admin",
    )
    _, super_token = _create_admin(
        client,
        db_session,
        admin_id="adm-frz-super",
        email="superfrz@decanddash.in",
        role="super_admin",
    )

    # Create a pending submission
    with freeze_clock(datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)):
        r = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_token}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/submissions/detail/710001/",
            },
        )
        assert r.status_code == 201

    # Club admin cannot freeze leaderboard or update settings
    assert (
        client.post(
            "/api/v1/admin/leaderboard/freeze",
            headers={"Authorization": f"Bearer {club_token}"},
            json={"confirm_with_pending": True},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/api/v1/admin/settings",
            headers={"Authorization": f"Bearer {club_token}"},
            json={"registration_enabled": False},
        ).status_code
        == 403
    )

    # Super admin cannot freeze while pending exists unless confirm_with_pending=true
    assert (
        client.post(
            "/api/v1/admin/leaderboard/freeze",
            headers={"Authorization": f"Bearer {super_token}"},
            json={"confirm_with_pending": False},
        ).status_code
        == 409
    )

    # Super admin updates settings (date edit blocked while active)
    assert (
        client.patch(
            "/api/v1/admin/settings",
            headers={"Authorization": f"Bearer {super_token}"},
            json={"start_date": "2026-12-02"},
        ).status_code
        == 409
    )
    upd = client.patch(
        "/api/v1/admin/settings",
        headers={"Authorization": f"Bearer {super_token}"},
        json={"registration_enabled": False, "reason": "Closing registrations"},
    )
    assert upd.status_code == 200
    assert upd.json()["data"]["registration_enabled"] is False

    # Super admin freezes leaderboard with confirmation
    frz = client.post(
        "/api/v1/admin/leaderboard/freeze",
        headers={"Authorization": f"Bearer {super_token}"},
        json={"confirm_with_pending": True, "reason": "Season concluded"},
    )
    assert frz.status_code == 200
    assert frz.json()["data"]["leaderboard_frozen"] is True
    snaps = db_session.scalar(
        select(func.count(LeaderboardSnapshot.id)).where(
            LeaderboardSnapshot.is_final.is_(True)
        )
    )
    assert snaps == 1


def test_notifications_activities_point_transactions_and_profile_update(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    stu1, s1_token = _create_student(
        client,
        db_session,
        student_id="stu-ntf-1",
        name="Notif One",
        reg_no="2023NTF01",
        email="ntf1@svce.ac.in",
    )
    _, s2_token = _create_student(
        client,
        db_session,
        student_id="stu-ntf-2",
        name="Notif Two",
        reg_no="2023NTF02",
        email="ntf2@svce.ac.in",
    )
    _, admin_token = _create_admin(
        client, db_session, admin_id="adm-ntf-1", email="admntf@decanddash.in"
    )

    with freeze_clock(datetime(2026, 12, 1, 8, 0, 0, tzinfo=IST)):
        # Daily login creates activity + point transaction
        dl = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {s1_token}"},
        )
        assert dl.status_code == 200

        # Submit & accept creates notification + activity + point transactions
        sub_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {s1_token}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/submissions/detail/720001/",
            },
        )
        sub_id = sub_res.json()["data"]["id"]

        acc = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={},
        )
        assert acc.status_code == 200

        # Fetch notifications
        ntf_res = client.get(
            "/api/v1/student/notifications",
            headers={"Authorization": f"Bearer {s1_token}"},
        )
        assert ntf_res.status_code == 200
        ntf_data = ntf_res.json()["data"]
        assert ntf_data["unread_count"] == 1
        notif_id = ntf_data["items"][0]["id"]
        assert ntf_data["items"][0]["type"] == "accepted"

        # IDOR check: stu2 cannot mark stu1's notification read
        assert (
            client.post(
                f"/api/v1/student/notifications/{notif_id}/read",
                headers={"Authorization": f"Bearer {s2_token}"},
            ).status_code
            == 404
        )

        # stu1 marks notification read
        read_res = client.post(
            f"/api/v1/student/notifications/{notif_id}/read",
            headers={"Authorization": f"Bearer {s1_token}"},
        )
        assert read_res.status_code == 200
        assert read_res.json()["data"]["is_read"] is True

        # Activities & point transactions
        acts = client.get(
            "/api/v1/student/activities",
            headers={"Authorization": f"Bearer {s1_token}"},
        ).json()["data"]
        assert len(acts) == 2

        txs = client.get(
            "/api/v1/student/point-transactions",
            headers={"Authorization": f"Bearer {s1_token}"},
        ).json()["data"]
        assert txs["total"] == 2  # daily_login + difficulty (legacy submission has 0 arena active-time bonus)

        # Mark achievements seen
        seen_res = client.post(
            "/api/v1/student/achievements/mark-seen",
            headers={"Authorization": f"Bearer {s1_token}"},
        )
        assert seen_res.status_code == 200
        assert seen_res.json()["data"]["updated_count"] >= 1

        # Update student profile
        prof = client.patch(
            "/api/v1/student/profile",
            headers={"Authorization": f"Bearer {s1_token}"},
            json={"name": "Notif One Updated", "leetcode_username": "new_lc_handle"},
        )
        assert prof.status_code == 200
        assert prof.json()["data"]["student"]["name"] == "Notif One Updated"
        assert prof.json()["data"]["student"]["leetcode_username"] == "new_lc_handle"
