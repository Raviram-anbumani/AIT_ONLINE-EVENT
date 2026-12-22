"""Stage 4 tests: Student submissions, submission history, and Admin manual verification."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

import app.core.dependencies as deps_module
from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.point_transaction import PointTransaction
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.submission import AdminAcceptSubmissionRequest
from app.services.submission_service import accept_submission
from tests.test_student_competition import freeze_clock


def _make_student(
    client: TestClient,
    db_session: Session,
    *,
    student_id: str,
    email: str,
    reg_no: str,
    leetcode_username: str,
) -> tuple[Student, str]:
    student = Student(
        id=student_id,
        name=f"Student {reg_no}",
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


def _make_admin(
    client: TestClient,
    db_session: Session,
    *,
    admin_id: str = "adm-rev-1",
    email: str = "reviewer@decanddash.in",
    role: str = "admin",
) -> tuple[Admin, str]:
    admin = Admin(
        id=admin_id,
        name="Club Reviewer",
        email=email,
        password_hash=hash_password("AdminPass123!"),
        role=role,
        title="Coordinator",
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


def test_student_submission_validation_manipulation_and_url_security(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    student_a, token_a = _make_student(
        client,
        db_session,
        student_id="stu-sub-a",
        email="suba@svce.ac.in",
        reg_no="2023CSE201",
        leetcode_username="suba_lc",
    )
    student_b, _ = _make_student(
        client,
        db_session,
        student_id="stu-sub-b",
        email="subb@svce.ac.in",
        reg_no="2023CSE202",
        leetcode_username="subb_lc",
    )

    with freeze_clock(datetime(2026, 12, 12, 12, 0, 0, tzinfo=IST)):
        # Client cannot inject student_id, timestamp, status, points, or reviewer
        for extra_field in [
            {"student_id": student_b.id},
            {"submitted_at": "2026-12-01T00:00:00+05:30"},
            {"status": "accepted"},
            {"awarded_difficulty_points": 999},
            {"awarded_time_bonus": 999},
            {"competition_day": 1},
            {"reviewed_by_admin_id": "adm-fake"},
        ]:
            res = client.post(
                "/api/v1/student/submissions",
                headers={"Authorization": f"Bearer {token_a}"},
                json={
                    "challenge_id": "dec-day-12",
                    "submission_url": "https://leetcode.com/problems/rotting-oranges/submissions/880001/",
                    **extra_field,
                },
            )
            assert res.status_code == 422

        # Invalid URLs and non-LeetCode hosts rejected
        bad_urls = [
            "http://leetcode.com/problems/rotting-oranges/submissions/880001/",
            "https://evil-leetcode.com/problems/rotting-oranges/submissions/880001/",
            "https://leetcode.com.evil.com/problems/rotting-oranges/submissions/880001/",
            "https://leetcode.com@evil.com/problems/rotting-oranges/submissions/880001/",
            "https://leetcode.com/problems/rotting-oranges/",
            "https://github.com/user/repo",
            "javascript:alert(1)",
        ]
        for bad_url in bad_urls:
            bad_res = client.post(
                "/api/v1/student/submissions",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"challenge_id": "dec-day-12", "submission_url": bad_url},
            )
            assert bad_res.status_code == 422

        # Future challenge submission rejected cleanly without leak (404)
        fut_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "challenge_id": "dec-day-15",
                "submission_url": "https://leetcode.com/problems/lru-cache/submissions/880002/",
            },
        )
        assert fut_res.status_code == 404

        # Past day submission rejected cleanly (400)
        past_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "challenge_id": "dec-day-11",
                "submission_url": "https://leetcode.com/problems/course-schedule-ii/submissions/880003/",
            },
        )
        assert past_res.status_code == 400

        # Valid noon IST submission succeeds & derives server identity/timestamp/pending status
        ok_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "challenge_id": "dec-day-12",
                "submission_url": "https://www.leetcode.com/problems/rotting-oranges/submissions/880004/",
            },
        )
        assert ok_res.status_code == 201
        item = ok_res.json()["data"]
        assert item["challenge_id"] == "dec-day-12"
        assert item["competition_day"] == 12
        assert item["competition_date"] == "2026-12-12"
        assert item["attempt_number"] == 1
        assert item["status"] == "pending"
        assert item["within_window"] is True
        assert "leetcode_submission_id" not in item
        assert "submission_url" not in item

        # Verify ownership stored in DB matches authenticated student_a and zero points awarded
        db_sub = db_session.get(Submission, item["id"])
        assert db_sub is not None
        assert db_sub.student_id == student_a.id
        assert db_sub.awarded_difficulty_points == 0
        assert db_sub.awarded_time_bonus == 0

        # Duplicate pending submission on same day blocked (409)
        dup_pending = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "challenge_id": "dec-day-12",
                "submission_url": "https://leetcode.com/problems/rotting-oranges/submissions/880005/",
            },
        )
        assert dup_pending.status_code == 409

        # Different student cannot submit the exact same LeetCode submission ID (409)
        _, token_b = _make_student_login_only(client, "subb@svce.ac.in")
        dup_lc = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_b}"},
            json={
                "challenge_id": "dec-day-12",
                "submission_url": "https://leetcode.com/problems/rotting-oranges/submissions/880004/",
            },
        )
        assert dup_lc.status_code == 409


def _make_student_login_only(client: TestClient, email: str) -> tuple[None, str]:
    res = client.post(
        "/api/v1/auth/student/login",
        json={"email": email, "password": "ValidPass123!"},
    )
    assert res.status_code == 200
    return None, res.json()["data"]["tokens"]["access_token"]


def test_submission_window_midnight_boundaries_and_season_bounds(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _, token = _make_student(
        client,
        db_session,
        student_id="stu-win-1",
        email="win@svce.ac.in",
        reg_no="2023CSE301",
        leetcode_username="win_lc",
    )

    # Before start rejected
    with freeze_clock(datetime(2026, 11, 30, 23, 59, 59, tzinfo=IST)):
        res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/770001/",
            },
        )
        assert res.status_code == 400

    # Day 1 at 11:59:59 PM IST allowed
    with freeze_clock(datetime(2026, 12, 1, 23, 59, 59, tzinfo=IST)):
        res_last_sec = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/770002/",
            },
        )
        assert res_last_sec.status_code == 201

    # Day 2 at 12:00:00 AM IST: Day 1 rejected, Day 2 allowed
    with freeze_clock(datetime(2026, 12, 2, 0, 0, 0, tzinfo=IST)):
        res_prev = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/770003/",
            },
        )
        assert res_prev.status_code == 400

        res_day2 = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "challenge_id": "dec-day-2",
                "submission_url": "https://leetcode.com/problems/product-of-array-except-self/submissions/770004/",
            },
        )
        assert res_day2.status_code == 201

    # After competition end (Dec 31 12:00:00 AM IST) rejected
    with freeze_clock(datetime(2026, 12, 31, 0, 0, 0, tzinfo=IST)):
        res_after = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "challenge_id": "dec-day-30",
                "submission_url": "https://leetcode.com/problems/burst-balloons/submissions/770005/",
            },
        )
        assert res_after.status_code == 400


def test_multiple_rejected_attempts_resubmission_and_history_privacy(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    student_a, token_a = _make_student(
        client,
        db_session,
        student_id="stu-hist-a",
        email="hista@svce.ac.in",
        reg_no="2023CSE401",
        leetcode_username="hista_lc",
    )
    _, token_b = _make_student(
        client,
        db_session,
        student_id="stu-hist-b",
        email="histb@svce.ac.in",
        reg_no="2023CSE402",
        leetcode_username="histb_lc",
    )
    admin, admin_token = _make_admin(client, db_session)

    t1 = datetime(2026, 12, 9, 8, 0, 0, tzinfo=IST)
    with freeze_clock(t1):
        att1 = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "challenge_id": "dec-day-9",
                "submission_url": "https://leetcode.com/problems/best-time-to-buy-and-sell-stock/submissions/660001/",
            },
        ).json()["data"]

    # Reject without reason blocked
    with freeze_clock(datetime(2026, 12, 9, 10, 0, 0, tzinfo=IST)):
        blank_rej = client.post(
            f"/api/v1/admin/submissions/{att1['id']}/reject",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"rejection_reason": "   "},
        )
        assert blank_rej.status_code == 422

        rej1 = client.post(
            f"/api/v1/admin/submissions/{att1['id']}/reject",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "rejection_reason": "Wrong Answer on edge case input.",
                "reviewer_note": "INTERNAL ONLY: check next submission carefully",
            },
        )
        assert rej1.status_code == 200
        assert rej1.json()["data"]["status"] == "rejected"
        assert rej1.json()["data"]["reviewed_by_admin_id"] == admin.id

        # Cannot reject twice or accept an already-rejected submission
        assert (
            client.post(
                f"/api/v1/admin/submissions/{att1['id']}/reject",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={"rejection_reason": "Second reject attempt"},
            ).status_code
            == 409
        )
        assert (
            client.post(
                f"/api/v1/admin/submissions/{att1['id']}/accept",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code
            == 409
        )

    # Attempt 2 while Day 9 window still open -> increments attempt_number=2
    t2 = datetime(2026, 12, 9, 14, 0, 0, tzinfo=IST)
    with freeze_clock(t2):
        att2 = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "challenge_id": "dec-day-9",
                "submission_url": "https://leetcode.com/submissions/detail/660002/",
            },
        )
        assert att2.status_code == 201
        att2_data = att2.json()["data"]
        assert att2_data["attempt_number"] == 2

    # Admin accepts Attempt 2; preserves original submitted_at, writes AuditLog, awards 0 pts
    t_rev = datetime(2026, 12, 10, 9, 0, 0, tzinfo=IST)
    with freeze_clock(t_rev):
        acc = client.post(
            f"/api/v1/admin/submissions/{att2_data['id']}/accept",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"reviewer_note": "Internal acceptance verification note"},
        )
        assert acc.status_code == 200
        acc_data = acc.json()["data"]
        assert acc_data["status"] == "accepted"
        assert acc_data["reviewed_by_admin_id"] == admin.id
        assert acc_data["reviewed_at"] is not None
        assert datetime.fromisoformat(acc_data["submitted_at"]) == t2.astimezone(timezone.utc)

        # Already accepted cannot be accepted again or rejected, and creates no extra audit log
        audit_before = db_session.scalar(
            select(func.count(AuditLog.id)).where(
                AuditLog.affected_record == att2_data["id"]
            )
        )
        assert audit_before == 1
        assert (
            client.post(
                f"/api/v1/admin/submissions/{att2_data['id']}/accept",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code
            == 409
        )
        assert (
            client.post(
                f"/api/v1/admin/submissions/{att2_data['id']}/reject",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={"rejection_reason": "Cannot flip after accept"},
            ).status_code
            == 409
        )
        assert (
            db_session.scalar(
                select(func.count(AuditLog.id)).where(
                    AuditLog.affected_record == att2_data["id"]
                )
            )
            == 1
        )

    # Accepted day prevents Attempt 3 even while same day open
    with freeze_clock(datetime(2026, 12, 9, 18, 0, 0, tzinfo=IST)):
        att3 = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "challenge_id": "dec-day-9",
                "submission_url": "https://leetcode.com/submissions/detail/660003/",
            },
        )
        assert att3.status_code == 409

    # Day 9 (Easy = 10 pts) submitted outside Coding Arena -> 1 difficulty ledger entry (total 10 pts)
    assert db_session.scalar(select(func.count(PointTransaction.id))) == 1
    assert (
        db_session.scalar(
            select(func.sum(PointTransaction.points)).where(
                PointTransaction.student_id == student_a.id
            )
        )
        == 10
    )

    # Student history: pagination, filtering, rejection_reason visible, reviewer_note hidden
    hist_res = client.get(
        "/api/v1/student/submissions?page=1&page_size=10&challenge_date=2026-12-09",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert hist_res.status_code == 200
    assert "INTERNAL ONLY" not in hist_res.text
    hist_items = hist_res.json()["data"]["items"]
    assert len(hist_items) == 2  # rejected attempt 1 preserved + accepted attempt 2

    only_rejected = client.get(
        "/api/v1/student/submissions?status=rejected",
        headers={"Authorization": f"Bearer {token_a}"},
    ).json()["data"]
    assert only_rejected["total"] == 1
    assert only_rejected["items"][0]["rejection_reason"] == "Wrong Answer on edge case input."

    # Student B sees 0 submissions and gets 404 on Student A's submission ID (IDOR prevention)
    assert (
        client.get(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {token_b}"},
        ).json()["data"]["total"]
        == 0
    )
    assert (
        client.get(
            f"/api/v1/student/submissions/{att1['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/student/submissions/{att1['id']}",
            headers={"Authorization": f"Bearer {token_a}"},
        ).status_code
        == 200
    )


def test_admin_review_rbac_queue_sorting_and_invalid_submission_guards(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    seed_core_reference_data(db_session)
    student, student_token = _make_student(
        client,
        db_session,
        student_id="stu-rbac-1",
        email="rbac1@svce.ac.in",
        reg_no="2023CSE501",
        leetcode_username="rbac_lc",
    )
    _, admin_token = _make_admin(client, db_session)

    # Create two submissions (one accepted Day 4, one newer pending Day 5, one older pending Day 4? Test ordering!)
    with freeze_clock(datetime(2026, 12, 4, 8, 0, 0, tzinfo=IST)):
        s_old_pending = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {student_token}"},
            json={
                "challenge_id": "dec-day-4",
                "submission_url": "https://leetcode.com/submissions/detail/440001/",
            },
        ).json()["data"]["id"]

    with freeze_clock(datetime(2026, 12, 5, 8, 0, 0, tzinfo=IST)):
        s_new_pending = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {student_token}"},
            json={
                "challenge_id": "dec-day-5",
                "submission_url": "https://leetcode.com/submissions/detail/440002/",
            },
        ).json()["data"]["id"]

    with freeze_clock(datetime(2026, 12, 5, 9, 0, 0, tzinfo=IST)):
        # Student token rejected on admin submission and challenge routes (401)
        assert (
            client.get(
                "/api/v1/admin/submissions",
                headers={"Authorization": f"Bearer {student_token}"},
            ).status_code
            == 401
        )
        assert (
            client.get(
                "/api/v1/admin/challenges",
                headers={"Authorization": f"Bearer {student_token}"},
            ).status_code
            == 401
        )

        # Admin queue returns oldest pending first by default
        q = client.get(
            "/api/v1/admin/submissions",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert q.status_code == 200
        q_items = q.json()["data"]["items"]
        assert [i["id"] for i in q_items] == [s_old_pending, s_new_pending]
        assert "password_hash" not in q.text

        assert (
            client.get(
                f"/api/v1/admin/submissions/{s_old_pending}",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code
            == 200
        )

        # Admin lacking REVIEW_SUBMISSIONS permission gets 403
        monkeypatch.setattr(deps_module, "has_permission", lambda *_args, **_kwargs: False)
        for method, path, body in [
            ("GET", "/api/v1/admin/submissions", None),
            ("GET", f"/api/v1/admin/submissions/{s_old_pending}", None),
            ("POST", f"/api/v1/admin/submissions/{s_old_pending}/accept", None),
            (
                "POST",
                f"/api/v1/admin/submissions/{s_old_pending}/reject",
                {"rejection_reason": "No permission check"},
            ),
        ]:
            resp = client.request(
                method,
                path,
                headers={"Authorization": f"Bearer {admin_token}"},
                json=body,
            )
            assert resp.status_code == 403

    monkeypatch.undo()

    # Future-dated or out-of-window pending submission cannot be accepted by admin
    future_ch = db_session.get(Challenge, "dec-day-20")
    assert future_ch is not None
    rogue_sub = Submission(
        student_id=student.id,
        challenge_id=future_ch.id,
        competition_day=20,
        leetcode_username=student.leetcode_username,
        submission_url="https://leetcode.com/submissions/detail/990001/",
        leetcode_submission_id="990001",
        status="pending",
        submitted_at=datetime(2026, 12, 20, 8, 0, 0, tzinfo=IST),
        within_window=True,
        attempt_number=1,
    )
    db_session.add(rogue_sub)
    db_session.commit()

    with freeze_clock(datetime(2026, 12, 5, 10, 0, 0, tzinfo=IST)):
        res_future = client.post(
            f"/api/v1/admin/submissions/{rogue_sub.id}/accept",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert res_future.status_code == 400


def test_concurrent_admin_accept_prevents_double_acceptance_per_day(
    migrated_engine, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    admin = Admin(
        id="adm-race-1",
        name="Race Admin",
        email="raceadmin@decanddash.in",
        password_hash=hash_password("AdminPass123!"),
        role="super_admin",
        title="Lead",
        department="CSE",
        is_active=True,
    )
    student = Student(
        id="stu-race-1",
        name="Race Student",
        reg_no="2023CSE601",
        email="racestu@svce.ac.in",
        college="SVCE",
        department="CSE",
        year="III Year",
        leetcode_username="race_stu",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add_all([admin, student])
    db_session.flush()

    submitted_ts = datetime(2026, 12, 6, 8, 0, 0, tzinfo=IST)
    sub1 = Submission(
        id="sub-race-1",
        student_id=student.id,
        challenge_id="dec-day-6",
        competition_day=6,
        leetcode_username=student.leetcode_username,
        submission_url="https://leetcode.com/submissions/detail/330001/",
        leetcode_submission_id="330001",
        status="pending",
        submitted_at=submitted_ts,
        within_window=True,
        attempt_number=1,
    )
    sub2 = Submission(
        id="sub-race-2",
        student_id=student.id,
        challenge_id="dec-day-6",
        competition_day=6,
        leetcode_username=student.leetcode_username,
        submission_url="https://leetcode.com/submissions/detail/330002/",
        leetcode_submission_id="330002",
        status="pending",
        submitted_at=submitted_ts,
        within_window=True,
        attempt_number=2,
    )
    db_session.add_all([sub1, sub2])
    db_session.commit()

    SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=migrated_engine,
        expire_on_commit=False,
    )
    review_ts = datetime(2026, 12, 6, 12, 0, 0, tzinfo=IST).astimezone(timezone.utc)

    def _try_accept(sub_id: str) -> str:
        sess = SessionLocal()
        try:
            adm = sess.get(Admin, "adm-race-1")
            accept_submission(
                sess,
                submission_id=sub_id,
                admin=adm,
                payload=AdminAcceptSubmissionRequest(reviewer_note="race test"),
                now_utc=review_ts,
            )
            return "accepted"
        except HTTPException as exc:
            return f"error:{exc.status_code}"
        finally:
            sess.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_try_accept, ["sub-race-1", "sub-race-2"]))

    assert outcomes.count("accepted") == 1
    assert outcomes.count("error:409") == 1
    assert (
        db_session.scalar(
            select(func.count(Submission.id)).where(
                Submission.student_id == student.id,
                Submission.competition_day == 6,
                Submission.status == "accepted",
            )
        )
        == 1
    )
    assert (
        db_session.scalar(
            select(func.count(AuditLog.id)).where(AuditLog.action == "SUBMISSION_ACCEPTED")
        )
        == 1
    )


def test_submission_leetcode_username_and_challenge_slug_validation(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)

    stu_no_lc = Student(
        id="stu-nolc-1",
        name="No LC Handle",
        reg_no="2023NLC01",
        email="nolc@svce.ac.in",
        college="SVCE",
        department="IT",
        year="Third Year",
        leetcode_username="",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    stu_with_lc = Student(
        id="stu-withlc-1",
        name="With LC Handle",
        reg_no="2023WLC01",
        email="withlc@svce.ac.in",
        college="SVCE",
        department="IT",
        year="Third Year",
        leetcode_username="valid_coder",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add_all([stu_no_lc, stu_with_lc])
    db_session.commit()

    tok_no_lc = client.post(
        "/api/v1/auth/student/login",
        json={"email": "nolc@svce.ac.in", "password": "ValidPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    tok_with_lc = client.post(
        "/api/v1/auth/student/login",
        json={"email": "withlc@svce.ac.in", "password": "ValidPass123!"},
    ).json()["data"]["tokens"]["access_token"]

    t_day1 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)
    with freeze_clock(t_day1):
        # 1. Missing leetcode_username when profile has none -> 422
        r_missing = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_no_lc}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/910001/",
            },
        )
        assert r_missing.status_code == 422

        # 2. URL for a different LeetCode problem (two-sum instead of group-anagrams) -> 422
        r_wrong_slug = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_with_lc}"},
            json={
                "challenge_id": "dec-day-1",
                "leetcode_username": "valid_coder",
                "submission_url": "https://leetcode.com/problems/two-sum/submissions/910002/",
            },
        )
        assert r_wrong_slug.status_code == 422

        # 3. Valid leetcode_username + matching Day 1 submission URL -> 201
        r_ok = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_no_lc}"},
            json={
                "challenge_id": "dec-day-1",
                "leetcode_username": "custom_lc_handle",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/910003/",
            },
        )
        assert r_ok.status_code == 201
        assert r_ok.json()["data"]["status"] == "pending"

        # Verify stored on Submission row
        saved = db_session.get(Submission, r_ok.json()["data"]["id"])
        assert saved is not None
        assert saved.leetcode_username == "custom_lc_handle"

        # 4. Duplicate submission on same day -> 409
        r_dup = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {tok_no_lc}"},
            json={
                "challenge_id": "dec-day-1",
                "leetcode_username": "custom_lc_handle",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/910004/",
            },
        )
        assert r_dup.status_code == 409


def test_admin_scoring_preview_and_out_of_window_override_policy(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)

    super_admin = Admin(
        id="adm-ovr-super",
        name="Override Super",
        email="ovrsuper@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="Lead",
        department="CSE",
        is_active=True,
    )
    club_admin = Admin(
        id="adm-ovr-club",
        name="Override Club",
        email="ovrclub@decanddash.in",
        password_hash=hash_password("ClubPass123!"),
        role="admin",
        title="Reviewer",
        department="CSE",
        is_active=True,
    )
    stu1 = Student(
        id="stu-ovr-1",
        name="Preview Student",
        reg_no="2023OVR01",
        email="ovr1@svce.ac.in",
        college="SVCE",
        department="IT",
        year="Third Year",
        leetcode_username="ovr_stu1",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add_all([super_admin, club_admin, stu1])
    db_session.commit()

    super_tok = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "ovrsuper@decanddash.in", "password": "SuperPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    club_tok = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "ovrclub@decanddash.in", "password": "ClubPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    stu_tok = client.post(
        "/api/v1/auth/student/login",
        json={"email": "ovr1@svce.ac.in", "password": "ValidPass123!"},
    ).json()["data"]["tokens"]["access_token"]

    # Day 1 is Medium (20 pts). Submitted at 08:00 AM IST -> +16 time bonus = 36 total
    t_day1 = datetime(2026, 12, 1, 8, 0, 0, tzinfo=IST)
    with freeze_clock(t_day1):
        sub_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_tok}"},
            json={
                "challenge_id": "dec-day-1",
                "leetcode_username": "ovr_stu1",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/920001/",
            },
        )
        assert sub_res.status_code == 201
        sub_id = sub_res.json()["data"]["id"]

    # Admin preview on Day 2 (delayed verification) still uses Day 1 08:00 IST (+16)
    with freeze_clock(datetime(2026, 12, 2, 15, 0, 0, tzinfo=IST)):
        q_res = client.get(
            "/api/v1/admin/submissions",
            headers={"Authorization": f"Bearer {club_tok}"},
        )
        assert q_res.status_code == 200
        item = next(x for x in q_res.json()["data"]["items"] if x["id"] == sub_id)
        assert item["expected_difficulty_points"] == 20
        assert item["expected_time_bonus"] == 0
        assert item["expected_solve_total"] == 20

        # Normal in-window acceptance without override flag
        acc_res = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers={"Authorization": f"Bearer {club_tok}"},
            json={},
        )
        assert acc_res.status_code == 200
        assert acc_res.json()["data"]["awarded_difficulty_points"] == 20
        assert acc_res.json()["data"]["awarded_time_bonus"] == 0

    # Out-of-window submission on Day 2 (late timestamp)
    late_sub = Submission(
        id="sub-late-ovr-1",
        student_id=stu1.id,
        challenge_id="dec-day-2",
        competition_day=2,
        leetcode_username="ovr_stu1",
        submission_url="https://leetcode.com/problems/product-of-array-except-self/submissions/920002/",
        leetcode_submission_id="920002",
        status="pending",
        submitted_at=datetime(2026, 12, 3, 0, 5, 0, tzinfo=IST).astimezone(timezone.utc),
        within_window=False,
        window_override_approved=False,
        attempt_number=1,
        is_demo=False,
    )
    db_session.add(late_sub)
    db_session.commit()

    with freeze_clock(datetime(2026, 12, 3, 10, 0, 0, tzinfo=IST)):
        # Normal accept blocked (400)
        assert (
            client.post(
                "/api/v1/admin/submissions/sub-late-ovr-1/accept",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={},
            ).status_code
            == 400
        )
        # Club Admin cannot override (403)
        assert (
            client.post(
                "/api/v1/admin/submissions/sub-late-ovr-1/accept",
                headers={"Authorization": f"Bearer {club_tok}"},
                json={"confirm_out_of_window_override": True, "override_reason": "Club attempt"},
            ).status_code
            == 403
        )
        # Super Admin override without reason -> 422
        assert (
            client.post(
                "/api/v1/admin/submissions/sub-late-ovr-1/accept",
                headers={"Authorization": f"Bearer {super_tok}"},
                json={"confirm_out_of_window_override": True},
            ).status_code
            == 422
        )
        # Super Admin override with reason -> 200 (difficulty awarded, 0 time bonus)
        ovr_res = client.post(
            "/api/v1/admin/submissions/sub-late-ovr-1/accept",
            headers={"Authorization": f"Bearer {super_tok}"},
            json={
                "confirm_out_of_window_override": True,
                "override_reason": "Verified server outage during submission",
            },
        )
        assert ovr_res.status_code == 200
        assert ovr_res.json()["data"]["window_override_approved"] is True
        assert ovr_res.json()["data"]["awarded_difficulty_points"] == 20
        assert ovr_res.json()["data"]["awarded_time_bonus"] == 0


def test_undo_accept_submission_reverts_points_and_unlocks_challenge(
    client, db_session
):
    seed_core_reference_data(db_session)
    super_admin = Admin(
        id="adm-undo-super",
        name="Undo Super",
        email="undosuper@decanddash.in",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
        title="Lead",
        department="IT",
        is_active=True,
    )
    stu1 = Student(
        id="stu-undo-1",
        name="Undo Student",
        reg_no="2024IT9001",
        email="undo1@svce.ac.in",
        college="SVCE",
        department="Information Technology. (B.Tech.)",
        year="Third Year",
        leetcode_username="undo_coder_1",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add_all([super_admin, stu1])
    db_session.commit()

    stu_tok = client.post(
        "/api/v1/auth/student/login",
        json={"email": "undo1@svce.ac.in", "password": "ValidPass123!"},
    ).json()["data"]["tokens"]["access_token"]
    admin_tok = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "undosuper@decanddash.in", "password": "SuperPass123!"},
    ).json()["data"]["tokens"]["access_token"]

    t_sub = datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST)
    with freeze_clock(t_sub):
        sub_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_tok}"},
            json={
                "challenge_id": "dec-day-1",
                "leetcode_username": "undo_coder_1",
                "submission_url": "https://leetcode.com/problems/group-anagrams/submissions/990001/",
            },
        )
        assert sub_res.status_code == 201, sub_res.text
        sub_id = sub_res.json()["data"]["id"]

        # Undoing a pending submission must return 400
        bad_undo = client.post(
            f"/api/v1/admin/submissions/{sub_id}/undo-accept",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert bad_undo.status_code == 400

        # Accept -> awards points & locks accepted_day_lock
        acc = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers={"Authorization": f"Bearer {admin_tok}"},
            json={},
        )
        assert acc.status_code == 200, acc.text
        acc_data = acc.json()["data"]
        assert acc_data["status"] == "accepted"
        assert acc_data["awarded_difficulty_points"] > 0

        tx_count_before = db_session.scalar(
            select(func.count(PointTransaction.id)).where(
                PointTransaction.related_submission_id == sub_id
            )
        )
        assert tx_count_before >= 1

        # Undo Accept -> status back to pending, points deducted, lock cleared, audit logged
        undo = client.post(
            f"/api/v1/admin/submissions/{sub_id}/undo-accept",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert undo.status_code == 200, undo.text
        undo_data = undo.json()["data"]
        assert undo_data["status"] == "pending"
        assert undo_data["awarded_difficulty_points"] == 0
        assert undo_data["awarded_time_bonus"] == 0
        assert undo_data["reviewed_at"] is None
        assert undo_data["reviewed_by_admin_id"] is None

        tx_count_after = db_session.scalar(
            select(func.count(PointTransaction.id)).where(
                PointTransaction.related_submission_id == sub_id
            )
        )
        assert tx_count_after == 0

        db_session.expire_all()
        sub_row = db_session.get(Submission, sub_id)
        assert sub_row is not None and sub_row.accepted_day_lock is None

        audit = db_session.scalar(
            select(AuditLog).where(
                AuditLog.affected_record == sub_id,
                AuditLog.action == "undo_accept",
            )
        )
        assert audit is not None

        # Re-accepting after undo cleanly re-awards the points
        re_acc = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers={"Authorization": f"Bearer {admin_tok}"},
            json={},
        )
        assert re_acc.status_code == 200, re_acc.text
        assert (
            re_acc.json()["data"]["awarded_difficulty_points"]
            == acc_data["awarded_difficulty_points"]
        )
