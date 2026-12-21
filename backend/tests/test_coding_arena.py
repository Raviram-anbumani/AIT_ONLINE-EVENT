"""Comprehensive API, concurrency, security, and end-to-end tests for Proctored Coding Arena."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.seed import seed_core_reference_data
from app.models.admin import Admin
from app.models.challenge import Challenge
from app.models.coding_session import CodingSession
from app.models.student import Student
from app.models.submission import Submission
from app.schemas.arena import ArenaExitRequest
from app.services.arena_service import exit_arena_session
from tests.test_student_competition import freeze_clock


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_student(
    client: TestClient,
    *,
    name: str,
    reg_no: str,
    email: str,
    lc_handle: str = "coder_handle",
) -> tuple[str, str]:
    res = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": name,
            "reg_no": reg_no,
            "email": email,
            "college": "SVCE",
            "department": "Information Technology",
            "year": "Third Year",
            "leetcode_username": lc_handle,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()["data"]
    return data["tokens"]["access_token"], data["student"]["id"]


def _seed_admin(db_session: Session, admin_id: str = "adm-arena-test") -> str:
    admin = Admin(
        id=admin_id,
        name="Arena Admin",
        email="arenaadmin@svce.ac.in",
        password_hash=hash_password("ArenaAdmin2026!"),
        role="super_admin",
        title="Competition Lead",
        department="AIT",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    return admin.id


def _login_admin(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "arenaadmin@svce.ac.in", "password": "ArenaAdmin2026!"},
    )
    assert res.status_code == 200, res.text
    return res.json()["data"]["tokens"]["access_token"]


def test_arena_consent_drafts_proctoring_and_submission_flow(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 1, 9, 15, 0, tzinfo=IST)):
        tok_stu, stu_id = _register_student(
            client,
            name="Arjun Arena",
            reg_no="2127240801101",
            email="arjun.arena@svce.ac.in",
        )
        adm_tok = _login_admin(client)

        # 1. Initial overview shows NOT_STARTED, 0/5 exits, 5 remaining
        ov0 = client.get("/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu))
        assert ov0.status_code == 200, ov0.text
        ov0_data = ov0.json()["data"]
        assert ov0_data["arena_status"] == "NOT_STARTED"
        assert ov0_data["exits_used"] == 0
        assert ov0_data["exits_remaining"] == 3
        assert ov0_data["max_exits"] == 3
        assert len(ov0_data["assessment_rules"]) == 15
        assert "Latest Submission Is Considered for Review" in " ".join(
            ov0_data["assessment_rules"]
        )
        assert "leetcode" not in str(ov0_data["challenge"]).lower()
        assert "leetcode" not in " ".join(ov0_data["assessment_rules"]).lower()
        assert len(ov0_data["supported_languages"]) == 5
        assert ov0_data["can_start_or_resume"] is True

        # 2. Cannot accept rules without checkbox confirmation
        bad_consent = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": False, "preferred_language": "python3"},
        )
        assert bad_consent.status_code == 422

        # 3. Accept rules & enter fullscreen -> READY then ACTIVE
        consent = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "python3"},
        )
        assert consent.status_code == 200, consent.text
        sess = consent.json()["data"]
        sess_id = sess["id"]
        assert sess["rules_accepted"] is True
        assert sess["current_language"] == "python3"
        assert sess["status"] == "READY"

        # Repeated consent resumes the SAME open session without creating a duplicate or exit
        consent_again = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "python3"},
        )
        assert consent_again.status_code == 200
        assert consent_again.json()["data"]["id"] == sess_id

        fs_enter = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
        )
        assert fs_enter.status_code == 200
        assert fs_enter.json()["data"]["status"] == "ACTIVE"

        # 4. Multi-language draft persistence (Python 3 + C++ drafts both retained)
        py_code = "class Solution:\n    def solve(self, nums):\n        return sum(nums)\n"
        cpp_code = "class Solution {\npublic:\n    int solve() { return 42; }\n};\n"
        assert (
            client.put(
                f"/api/v1/student/arena/sessions/{sess_id}/draft",
                headers=_auth(tok_stu),
                json={"language": "python3", "source_code": py_code, "active_language": True},
            ).status_code
            == 200
        )
        assert (
            client.put(
                f"/api/v1/student/arena/sessions/{sess_id}/draft",
                headers=_auth(tok_stu),
                json={"language": "cpp", "source_code": cpp_code, "active_language": True},
            ).status_code
            == 200
        )

        # 5. Proctoring events: fullscreen exit pauses timer & logs count WITHOUT consuming exit attempt
        ev_fs_exit = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={"event_type": "FULLSCREEN_EXIT", "is_fullscreen": False, "is_visible": True},
        )
        assert ev_fs_exit.status_code == 200
        assert ev_fs_exit.json()["data"]["status"] == "PAUSED"
        assert ev_fs_exit.json()["data"]["fullscreen_exit_count"] == 1

        ev_tab = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={"event_type": "TAB_HIDDEN", "is_fullscreen": False, "is_visible": False},
        )
        assert ev_tab.status_code == 200
        assert ev_tab.json()["data"]["visibility_hidden_count"] == 1

        ev_blur = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={"event_type": "WINDOW_BLUR", "is_fullscreen": False, "is_visible": False},
        )
        assert ev_blur.status_code == 200
        assert ev_blur.json()["data"]["blur_count"] == 1

        # Re-grant fullscreen resumes ACTIVE
        client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
        )

        # Overview confirms both drafts persisted and ZERO exit attempts consumed so far
        ov_mid = client.get("/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)).json()["data"]
        assert ov_mid["exits_used"] == 0
        assert ov_mid["exits_remaining"] == 3
        assert ov_mid["active_session"]["drafts"]["python3"] == py_code
        assert ov_mid["active_session"]["drafts"]["cpp"] == cpp_code

        # 6. Empty code rejected; valid submit creates PENDING_REVIEW submission & idempotency holds
        empty_sub = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": "   \n  "},
        )
        assert empty_sub.status_code == 422

        idem_key = "submit-v1-abc-123"
        sub1 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": py_code, "idempotency_key": idem_key},
        )
        assert sub1.status_code in (200, 201), sub1.text
        sub1_data = sub1.json()["data"]
        assert sub1_data["submission_mode"] == "coding_arena"
        assert sub1_data["verification_status"] == "PENDING_REVIEW"
        assert sub1_data["programming_language"] == "python3"
        assert sub1_data["source_code"] == py_code
        assert sub1_data["coding_session_id"] == sess_id

        # Duplicate retry with same idempotency_key returns same submission (no duplicate row)
        sub1_dup = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": py_code, "idempotency_key": idem_key},
        )
        assert sub1_dup.status_code in (200, 201), sub1_dup.text
        assert sub1_dup.json()["data"]["id"] == sub1_data["id"]

        # Submitting NEVER consumes an exit attempt
        ov_post_sub = client.get(
            "/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)
        ).json()["data"]
        assert ov_post_sub["exits_used"] == 0
        assert ov_post_sub["exits_remaining"] == 3
        assert ov_post_sub["arena_status"] == "PENDING_ADMIN_VERIFICATION"

        # 7. Admin Verification Queue shows complete untruncated source, language, LeetCode link & proctoring events
        adm_list = client.get("/api/v1/admin/submissions", headers=_auth(adm_tok))
        assert adm_list.status_code == 200
        found = [x for x in adm_list.json()["data"]["items"] if x["id"] == sub1_data["id"]]
        assert len(found) == 1
        assert found[0]["submission_mode"] == "coding_arena"
        assert found[0]["source_code"] == py_code
        assert found[0]["programming_language"] == "python3"
        assert found[0]["challenge_leetcode_url"].startswith("https://leetcode.com/problems/")

        adm_detail = client.get(
            f"/api/v1/admin/submissions/{sub1_data['id']}", headers=_auth(adm_tok)
        )
        assert adm_detail.status_code == 200
        detail_data = adm_detail.json()["data"]
        assert detail_data["source_code"] == py_code
        assert detail_data["student_exits_used"] == 0
        assert detail_data["student_exits_remaining"] == 3
        assert len(detail_data["proctoring_events"]) >= 3

        # 8. Admin rejects Version 1 -> REJECTED_RETRY_AVAILABLE without consuming exit
        rej = client.post(
            f"/api/v1/admin/submissions/{sub1_data['id']}/reject",
            headers=_auth(adm_tok),
            json={"rejection_reason": "Fails edge case with negative integers on LeetCode"},
        )
        assert rej.status_code == 200
        assert rej.json()["data"]["verification_status"] == "REJECTED"

        ov_after_rej = client.get(
            "/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)
        ).json()["data"]
        assert ov_after_rej["exits_used"] == 0
        assert ov_after_rej["exits_remaining"] == 3
        assert ov_after_rej["arena_status"] == "REJECTED_RETRY_AVAILABLE"

        # 9. Student submits refined Version 2 -> Admin Accepts -> Auto-scores + closes session COMPLETED_ACCEPTED
        v2_code = "class Solution:\n    def solve(self, nums):\n        return sum(max(x, 0) for x in nums)\n"
        sub2 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": v2_code, "idempotency_key": "v2-fixed"},
        )
        assert sub2.status_code in (200, 201), sub2.text
        sub2_id = sub2.json()["data"]["id"]
        assert sub2.json()["data"]["attempt_number"] == 2

        acc = client.post(
            f"/api/v1/admin/submissions/{sub2_id}/accept",
            headers=_auth(adm_tok),
            json={"reviewer_note": "Verified Accepted on LeetCode"},
        )
        assert acc.status_code == 200
        acc_data = acc.json()["data"]
        assert acc_data["verification_status"] == "ACCEPTED"
        assert acc_data["awarded_difficulty_points"] > 0

        ov_done = client.get(
            "/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)
        ).json()["data"]
        assert ov_done["arena_status"] == "COMPLETED_ACCEPTED"
        assert ov_done["can_start_or_resume"] is False

        # Student dashboard reflects points & completed state
        dash = client.get("/api/v1/student/dashboard", headers=_auth(tok_stu)).json()["data"]
        assert dash["accepted_challenges_count"] == 1
        assert dash["total_points"] >= acc_data["awarded_difficulty_points"]

        # Accepted session row updated cleanly
        db_session.expire_all()
        db_sess = db_session.get(CodingSession, sess_id)
        assert db_sess is not None
        assert db_sess.status == "COMPLETED_ACCEPTED"
        assert db_sess.student_id == stu_id


def test_five_exit_limit_draft_carryover_and_attempt_exhaustion(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)

    with freeze_clock(datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST)):
        tok_stu, _ = _register_student(
            client,
            name="Exits Tester",
            reg_no="2127240801102",
            email="exits.tester@svce.ac.in",
        )

        last_code = ""
        for exit_idx in range(1, 4):
            consent = client.post(
                "/api/v1/student/arena/challenges/dec-day-1/consent",
                headers=_auth(tok_stu),
                json={"accepted_rules": True, "preferred_language": "cpp"},
            )
            assert consent.status_code == 200, f"Consent {exit_idx} failed: {consent.text}"
            sess_data = consent.json()["data"]
            assert sess_data["session_number"] == exit_idx

            # Prior exit draft carried over automatically!
            if exit_idx > 1:
                assert sess_data["drafts"]["cpp"] == last_code

            client.post(
                f"/api/v1/student/arena/sessions/{sess_data['id']}/enter-fullscreen",
                headers=_auth(tok_stu),
            )
            last_code = f"// attempt {exit_idx} draft\nclass Solution {{ public: int x = {exit_idx}; }};\n"
            client.put(
                f"/api/v1/student/arena/sessions/{sess_data['id']}/draft",
                headers=_auth(tok_stu),
                json={"language": "cpp", "source_code": last_code, "active_language": True},
            )

            exit_res = client.post(
                f"/api/v1/student/arena/sessions/{sess_data['id']}/exit",
                headers=_auth(tok_stu),
                json={"confirm_exit": True, "language": "cpp", "source_code": last_code},
            )
            assert exit_res.status_code == 200, exit_res.text
            ov_after = exit_res.json()["data"]
            assert ov_after["exits_used"] == exit_idx
            assert ov_after["exits_remaining"] == 3 - exit_idx

            # Idempotent duplicate exit call on same exited session must NOT increment further
            dup_exit = client.post(
                f"/api/v1/student/arena/sessions/{sess_data['id']}/exit",
                headers=_auth(tok_stu),
                json={"confirm_exit": True},
            )
            assert dup_exit.status_code == 200
            assert dup_exit.json()["data"]["exits_used"] == exit_idx

        # 4th attempt must be strictly blocked with 403 / ATTEMPTS_EXHAUSTED
        ov_final = client.get(
            "/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)
        ).json()["data"]
        assert ov_final["exits_used"] == 3
        assert ov_final["exits_remaining"] == 0
        assert ov_final["arena_status"] == "ATTEMPTS_EXHAUSTED"
        assert ov_final["can_start_or_resume"] is False

        sixth = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "cpp"},
        )
        assert sixth.status_code == 403

        # Other day's challenge (e.g. Day 2 when Day 2 opens) stays completely independent!
        with freeze_clock(datetime(2026, 12, 2, 10, 0, 0, tzinfo=IST)):
            day2_ov = client.get(
                "/api/v1/student/arena/challenges/dec-day-2", headers=_auth(tok_stu)
            )
            assert day2_ov.status_code == 200
            assert day2_ov.json()["data"]["exits_used"] == 0
            assert day2_ov.json()["data"]["exits_remaining"] == 3
            assert day2_ov.json()["data"]["can_start_or_resume"] is True


def test_arena_ownership_isolation_future_challenge_and_concurrent_exit_guard(
    client: TestClient, db_session: Session, migrated_engine
) -> None:
    seed_core_reference_data(db_session)

    with freeze_clock(datetime(2026, 12, 1, 11, 0, 0, tzinfo=IST)):
        tok_a, stu_a_id = _register_student(
            client,
            name="Student Alpha",
            reg_no="2127240801103",
            email="alpha.arena@svce.ac.in",
        )
        tok_b, _ = _register_student(
            client,
            name="Student Beta",
            reg_no="2127240801104",
            email="beta.arena@svce.ac.in",
        )

        # Future challenge Day 2 cannot be accessed on Day 1
        fut = client.get("/api/v1/student/arena/challenges/dec-day-2", headers=_auth(tok_a))
        assert fut.status_code == 404

        consent_a = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_a),
            json={"accepted_rules": True, "preferred_language": "java"},
        )
        assert consent_a.status_code == 200
        sess_a_id = consent_a.json()["data"]["id"]

        # Student B cannot read, save draft, log event, submit, or exit Student A's session!
        assert (
            client.put(
                f"/api/v1/student/arena/sessions/{sess_a_id}/draft",
                headers=_auth(tok_b),
                json={"language": "java", "source_code": "// hijacked"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/student/arena/sessions/{sess_a_id}/events",
                headers=_auth(tok_b),
                json={"event_type": "HEARTBEAT", "is_fullscreen": True, "is_visible": True},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/student/arena/sessions/{sess_a_id}/submit",
                headers=_auth(tok_b),
                json={"language": "java", "source_code": "class Solution {}"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/student/arena/sessions/{sess_a_id}/exit",
                headers=_auth(tok_b),
                json={"confirm_exit": True},
            ).status_code
            == 403
        )

        # Concurrent exit calls across separate DB sessions increment exit count by AT MOST 1
        SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=migrated_engine,
            expire_on_commit=False,
        )
        now_utc = datetime(2026, 12, 1, 11, 5, 0, tzinfo=IST).astimezone(timezone.utc)

        def _do_exit(_idx: int) -> int:
            s = SessionLocal()
            try:
                stu = s.get(Student, stu_a_id)
                ov = exit_arena_session(
                    s,
                    student=stu,
                    session_id=sess_a_id,
                    payload=ArenaExitRequest(confirm_exit=True),
                    now_utc=now_utc,
                )
                return ov.exits_used
            finally:
                s.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            exit_counts = list(pool.map(_do_exit, range(4)))
        assert all(c == 1 for c in exit_counts)

        db_session.expire_all()
        exited = list(
            db_session.scalars(
                select(CodingSession).where(
                    CodingSession.challenge_id == "dec-day-1",
                    CodingSession.status == "EXITED_UNSUCCESSFUL",
                )
            ).all()
        )
        assert len(exited) == 1
        assert exited[0].exit_slot == 1


def test_admin_settings_challenge_formats_and_cleanup_arena_integration(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 1, 14, 0, 0, tzinfo=IST)):
        adm_tok = _login_admin(client)
        tok_stu, _ = _register_student(
            client,
            name="Cleanup Student",
            reg_no="2127240801105",
            email="cleanup.arena@svce.ac.in",
        )

        # Admin updates supported languages on competition settings & creates structured challenge on Day 5
        upd = client.patch(
            "/api/v1/admin/settings",
            headers=_auth(adm_tok),
            json={"supported_languages": ["python3", "cpp", "java"]},
        )
        assert upd.status_code == 200
        assert upd.json()["data"]["supported_languages"] == ["cpp", "java", "python3"]

        ed = client.patch(
            "/api/v1/admin/challenges/dec-day-5",
            headers=_auth(adm_tok),
            json={
                "input_format": "Integer array nums and target int",
                "output_format": "Two indices",
                "constraints_text": "2 <= nums.length <= 10^4",
                "examples": [{"input": "nums=[2,7], target=9", "output": "[0,1]"}],
                "supported_languages": ["python3", "cpp"],
                "starter_code": {"python3": "def twoSum(nums, target):\n    pass\n"},
            },
        )
        assert ed.status_code == 200, ed.text
        assert ed.json()["data"]["supported_languages"] == ["cpp", "python3"]
        assert ed.json()["data"]["input_format"] == "Integer array nums and target int"

        # Student submits via Arena on Day 1
        sess_id = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "python3"},
        ).json()["data"]["id"]
        client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": "print('hello arena')"},
        )

        # Safe database cleanup Option 1 wipes submissions AND coding_sessions + events cleanly while preserving challenges!
        clean = client.post(
            "/api/v1/admin/settings/cleanup/submissions-and-communications",
            headers=_auth(adm_tok),
            json={"confirmation_phrase": "CLEAR SUBMISSIONS"},
        )
        assert clean.status_code == 200, clean.text
        deleted = clean.json()["data"]["deleted_counts"]
        assert deleted["submissions"] == 1
        assert deleted["coding_sessions"] == 1
        assert deleted["coding_session_events"] >= 2

        ov_reset = client.get(
            "/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)
        ).json()["data"]
        assert ov_reset["exits_used"] == 0
        assert ov_reset["exits_remaining"] == 3
        assert ov_reset["submissions"] == []


def test_active_time_bonus_pool_replace_and_no_student_leetcode_leak(
    client: TestClient, db_session: Session
) -> None:
    """Verify clean Missing schedule start, manual next-day/pool add, upcoming replace archival,
    multi-span active-time bonus excluding admin review wait, and zero student LeetCode leakage.
    """
    seed_core_reference_data(db_session, include_challenges=False)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)):
        adm_tok = _login_admin(client)
        tok_stu, _ = _register_student(
            client,
            name="Clean Start Student",
            reg_no="2127240801199",
            email="clean.start@svce.ac.in",
        )

        # 1. With include_challenges=False, today's slot starts Missing
        today_missing = client.get("/api/v1/student/challenges/today", headers=_auth(tok_stu))
        assert today_missing.status_code == 200
        assert today_missing.json()["data"]["available"] is False
        assert today_missing.json()["data"]["challenge"] is None

        cal_missing = client.get("/api/v1/student/calendar", headers=_auth(tok_stu)).json()["data"]
        assert cal_missing["days"][0]["state"] == "Missing"
        assert cal_missing["days"][0]["challenge"] is None

        # 2. Manual creation with day_number=None auto-assigns Day 1, then Day 2; save_to_pool adds to Pool
        c1_res = client.post(
            "/api/v1/admin/challenges",
            headers=_auth(adm_tok),
            json={
                "day_number": None,
                "title": "Binary Search Minimum",
                "leetcode_url": "https://leetcode.com/problems/koko-eating-bananas/",
                "difficulty": "Medium",
                "topic": "Binary Search",
                "description": "Find minimum integer `k` so total hours $\\le h$.",
                "hint": "Binary search over range [1, max(piles)].",
            },
        )
        assert c1_res.status_code == 201, c1_res.text
        c1_data = c1_res.json()["data"]
        assert c1_data["day_number"] == 1
        assert c1_data["leetcode_url"] == "https://leetcode.com/problems/koko-eating-bananas/"

        c2_res = client.post(
            "/api/v1/admin/challenges",
            headers=_auth(adm_tok),
            json={
                "day_number": None,
                "title": "Upcoming Day Two",
                "leetcode_url": "https://leetcode.com/problems/valid-parentheses/",
                "difficulty": "Easy",
                "topic": "Stack",
                "description": "Check valid bracket matching.",
            },
        )
        assert c2_res.status_code == 201
        assert c2_res.json()["data"]["day_number"] == 2

        pool_res = client.post(
            "/api/v1/admin/challenges",
            headers=_auth(adm_tok),
            json={
                "save_to_pool": True,
                "title": "Pooled Replacement Problem",
                "leetcode_url": "https://leetcode.com/problems/coin-change/",
                "difficulty": "Hard",
                "topic": "DP",
                "description": "Minimum coins to form target amount.",
            },
        )
        assert pool_res.status_code == 201
        pool_id = pool_res.json()["data"]["id"]
        assert pool_res.json()["data"]["schedule_status"] == "pool"

        # 3. Upcoming Day 2 replacement swaps cleanly from Pool; active Day 1 replacement is blocked
        repl_day1 = client.post(
            "/api/v1/admin/challenges/days/1/replace",
            headers=_auth(adm_tok),
            json={"pool_challenge_id": pool_id, "confirm_replace": True},
        )
        assert repl_day1.status_code in (400, 409)

        repl_day2 = client.post(
            "/api/v1/admin/challenges/days/2/replace",
            headers=_auth(adm_tok),
            json={"pool_challenge_id": pool_id, "confirm_replace": True},
        )
        assert repl_day2.status_code == 200, repl_day2.text
        assert repl_day2.json()["data"]["title"] == "Pooled Replacement Problem"
        assert repl_day2.json()["data"]["day_number"] == 2

        pool_after = client.get("/api/v1/admin/challenges/pool", headers=_auth(adm_tok)).json()["data"]
        assert [p["title"] for p in pool_after] == ["Upcoming Day Two"]

        # 4. Student opens Arena on Day 1 & verifies ZERO LeetCode leakage across ALL student responses
        ov = client.get(f"/api/v1/student/arena/challenges/{c1_data['id']}", headers=_auth(tok_stu))
        assert ov.status_code == 200
        assert "leetcode.com" not in ov.text.lower()
        assert "leetcode_url" not in ov.text
        assert "leetcode_number" not in ov.text

        today_after = client.get("/api/v1/student/challenges/today", headers=_auth(tok_stu))
        assert "leetcode.com" not in today_after.text.lower()
        assert "leetcode_number" not in today_after.text

        sess = client.post(
            f"/api/v1/student/arena/challenges/{c1_data['id']}/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "python3"},
        ).json()["data"]
        sess_id = sess["id"]

        # Active coding session split across pause/resume totaling 1020s (~17 min -> >15-30m tier = +8 pts)
        r1 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
            json={},
        )
        assert r1.status_code == 200

    with freeze_clock(datetime(2026, 12, 1, 9, 10, 0, tzinfo=IST)):
        # 600s active -> pause on fullscreen exit
        r2 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={"event_type": "FULLSCREEN_EXIT", "is_fullscreen": False, "is_visible": True},
        )
        assert r2.status_code == 200

    # Paused for 2 hours! Must NOT count toward active solving time
    with freeze_clock(datetime(2026, 12, 1, 11, 10, 0, tzinfo=IST)):
        r3 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
            json={},
        )
        assert r3.status_code == 200

    with freeze_clock(datetime(2026, 12, 1, 11, 17, 0, tzinfo=IST)):
        # Additional 420s -> total 1020s (17m -> +8 bonus!)
        sub_res = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": "class Solution:\n    def solve(self): return 42"},
        )
        assert sub_res.status_code == 201, sub_res.text
        sub_data = sub_res.json()["data"]
        assert sub_data["active_solving_seconds"] == 1020
        assert sub_data["exit_modal_seconds"] == 7200
        assert sub_data["total_time_seconds"] == 8220
        assert "leetcode" not in sub_res.text.lower()

    # Delayed Admin review (2 days later): admin still gets leetcode_url + source_code.
    # Linear bonus uses cumulative total_time_seconds (1020 active + 7200 paused = 8220s -> 0 pts)
    with freeze_clock(datetime(2026, 12, 3, 18, 0, 0, tzinfo=IST)):
        q = client.get("/api/v1/admin/submissions", headers=_auth(adm_tok)).json()["data"]["items"]
        target = next(s for s in q if s["id"] == sub_data["id"])
        assert target["challenge_leetcode_url"] == "https://leetcode.com/problems/koko-eating-bananas/"
        assert target["expected_difficulty_points"] == 20
        assert target["expected_time_bonus"] == 0

        acc = client.post(
            f"/api/v1/admin/submissions/{sub_data['id']}/accept",
            headers=_auth(adm_tok),
            json={},
        )
        assert acc.status_code == 200
        assert acc.json()["data"]["awarded_difficulty_points"] == 20
        assert acc.json()["data"]["awarded_time_bonus"] == 0


def test_archived_challenge_submissions_and_clean_zero_schedule_sync(
    client: TestClient, db_session: Session
) -> None:
    """Regression test:
    1) Archived historical challenges referenced by submissions must NOT raise ValidationError 500
       on /admin/submissions, /admin/dashboard, or /student/submissions.
    2) A clean 30-day competition with 0 active problems must return consistent, non-contradictory
       metrics across /admin/dashboard, /student/challenges/today, and /student/calendar.
    """
    seed_core_reference_data(db_session, include_challenges=False)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 3, 10, 0, 0, tzinfo=IST)):
        adm_tok = _login_admin(client)
        tok_stu, stu_id = _register_student(
            client,
            name="Historical Archive Student",
            reg_no="2127240801188",
            email="archive.sync@svce.ac.in",
            lc_handle="archsync",
        )

        # Insert an archived challenge (day_number=None, challenge_date=None) referenced by two submissions
        archived = Challenge(
            id="arch-hist-1",
            day_number=None,
            challenge_date=None,
            schedule_status="archived",
            archived_at=datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc),
            title="Archived Historical Two Sum",
            leetcode_number=1,
            slug="archived-two-sum",
            leetcode_url="https://leetcode.com/problems/two-sum/",
            difficulty="Easy",
            topic="Arrays",
            estimated_time="15 min",
            summary="Archived historical prompt.",
            hint="",
        )
        db_session.add(archived)
        db_session.flush()

        sub_acc = Submission(
            id="sub-arch-acc",
            student_id=stu_id,
            challenge_id="arch-hist-1",
            competition_day=1,
            submission_mode="coding_arena",
            programming_language="python3",
            source_code="def solve(): return 1",
            leetcode_username="archsync",
            active_solving_seconds=180,
            elapsed_seconds_at_submit=180,
            exit_count_at_submit=0,
            status="accepted",
            accepted_day_lock=1,
            submitted_at=datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST).astimezone(timezone.utc),
            within_window=True,
            attempt_number=1,
            awarded_difficulty_points=10,
            awarded_time_bonus=15,
            scoring_config_version=1,
        )
        sub_pend = Submission(
            id="sub-arch-pend",
            student_id=stu_id,
            challenge_id="arch-hist-1",
            competition_day=2,
            submission_mode="coding_arena",
            programming_language="python3",
            source_code="def solve(): return 2",
            leetcode_username="archsync",
            active_solving_seconds=240,
            elapsed_seconds_at_submit=240,
            exit_count_at_submit=0,
            status="pending",
            accepted_day_lock=None,
            submitted_at=datetime(2026, 12, 2, 10, 0, 0, tzinfo=IST).astimezone(timezone.utc),
            within_window=True,
            attempt_number=1,
        )
        db_session.add_all([sub_acc, sub_pend])
        db_session.commit()

        # 1. Endpoints referencing archived challenge submissions must return 200 OK with derived competition_date
        adm_subs_res = client.get("/api/v1/admin/submissions", headers=_auth(adm_tok))
        assert adm_subs_res.status_code == 200, adm_subs_res.text
        adm_items = adm_subs_res.json()["data"]["items"]
        assert len(adm_items) == 2
        by_id = {item["id"]: item for item in adm_items}
        assert by_id["sub-arch-acc"]["competition_date"] == "2026-12-01"
        assert by_id["sub-arch-pend"]["competition_date"] == "2026-12-02"
        assert by_id["sub-arch-acc"]["challenge_title"] == "Archived Historical Two Sum"

        stu_subs_res = client.get("/api/v1/student/submissions", headers=_auth(tok_stu))
        assert stu_subs_res.status_code == 200, stu_subs_res.text
        assert len(stu_subs_res.json()["data"]["items"]) == 2
        assert stu_subs_res.json()["data"]["items"][0]["competition_date"] in ("2026-12-01", "2026-12-02")

        # 2. Admin dashboard summary must return 200 OK with exact, non-contradictory DB metrics
        dash_res = client.get("/api/v1/admin/dashboard", headers=_auth(adm_tok))
        assert dash_res.status_code == 200, dash_res.text
        dash = dash_res.json()["data"]
        assert dash["total_days"] == 30
        assert dash["assigned_challenges"] == 0
        assert dash["published_challenges"] == 0
        assert dash["scheduled_challenges"] == 0
        assert dash["draft_challenges"] == 0
        assert dash["missing_challenge_slots"] == 30
        assert dash["pool_challenges_count"] == 0
        assert dash["today_challenge_assigned"] is False
        assert dash["today_challenge_status"] == "unassigned"
        assert dash["pending_submissions"] == 1
        assert dash["accepted_submissions"] == 1
        assert dash["rejected_submissions"] == 0
        assert dash["total_registered_students"] == 1
        assert len(dash["recent_submissions"]) == 2

        # Daily series reflects strictly real DB rows (zero fabricated baseline)
        series_by_day = {pt["day"]: pt for pt in dash["daily_submission_series"]}
        assert series_by_day[1] == {"day": 1, "accepted": 1, "pending": 0, "rejected": 0}
        assert series_by_day[2] == {"day": 2, "accepted": 0, "pending": 1, "rejected": 0}
        assert series_by_day[3] == {"day": 3, "accepted": 0, "pending": 0, "rejected": 0}

        # Admin rejects pending submission -> pending becomes 0, rejected becomes 1
        rej = client.post(
            "/api/v1/admin/submissions/sub-arch-pend/reject",
            headers=_auth(adm_tok),
            json={"rejection_reason": "Time limit exceeded", "reviewer_note": "Failed stress test"},
        )
        assert rej.status_code == 200, rej.text
        dash_after = client.get("/api/v1/admin/dashboard", headers=_auth(adm_tok)).json()["data"]
        assert dash_after["pending_submissions"] == 0
        assert dash_after["rejected_submissions"] == 1
        series_after = {pt["day"]: pt for pt in dash_after["daily_submission_series"]}
        assert series_after[2] == {"day": 2, "accepted": 0, "pending": 0, "rejected": 1}


def test_strict_exam_proctoring_pause_resume_navigation_and_accepted_exit_guard(
    client: TestClient, db_session: Session
) -> None:
    """Verify strict exam-style proctoring rules:
    - WINDOW_BLUR, TAB_HIDDEN, FULLSCREEN_EXIT, and NAVIGATION_ATTEMPT immediately pause the timer.
    - WINDOW_FOCUS and TAB_VISIBLE log telemetry WITHOUT auto-resuming ACTIVE state.
    - Repeated blur/focus toggles stay PAUSED and consume 0 exit attempts.
    - Explicit exit requires confirm_exit=True, records reason/idempotency, and saves latest draft.
    - Accepted challenge blocks /exit and /enter-fullscreen so accepted submissions never consume exits.
    """
    seed_core_reference_data(db_session)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST)):
        adm_tok = _login_admin(client)
        tok_stu, _ = _register_student(
            client,
            name="Proctor Strict Student",
            reg_no="2127240801177",
            email="strict.proctor@svce.ac.in",
            lc_handle="strictproctor",
        )
        consent = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "python3"},
        )
        assert consent.status_code == 200
        sess_id = consent.json()["data"]["id"]

        fs = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
        )
        assert fs.status_code == 200
        assert fs.json()["data"]["status"] == "ACTIVE"

    # Active coding for 120 seconds before Alt+Tab / WINDOW_BLUR
    with freeze_clock(datetime(2026, 12, 1, 10, 2, 0, tzinfo=IST)):
        blur_res = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={"event_type": "WINDOW_BLUR", "is_fullscreen": True, "is_visible": True},
        )
        assert blur_res.status_code == 200
        bdata = blur_res.json()["data"]
        assert bdata["status"] == "PAUSED"
        assert bdata["blur_count"] == 1
        assert bdata["active_duration_seconds"] == 120

    # Student switches focus back 5 minutes later + toggles blur/focus repeatedly: MUST stay PAUSED!
    with freeze_clock(datetime(2026, 12, 1, 10, 7, 0, tzinfo=IST)):
        foc_res = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={"event_type": "WINDOW_FOCUS", "is_fullscreen": True, "is_visible": True},
        )
        assert foc_res.status_code == 200
        assert foc_res.json()["data"]["status"] == "PAUSED"
        assert foc_res.json()["data"]["active_duration_seconds"] == 120

        # Heartbeat also must NOT unpause a paused session
        hb_res = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={"event_type": "HEARTBEAT", "is_fullscreen": True, "is_visible": True},
        )
        assert hb_res.status_code == 200
        assert hb_res.json()["data"]["status"] == "PAUSED"

        # Repeated blur + navigation attempt keeps active timer frozen & consumes 0 exit attempts
        nav_res = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={
                "event_type": "NAVIGATION_ATTEMPT",
                "is_fullscreen": False,
                "is_visible": True,
                "metadata": {"source": "browser_history"},
            },
        )
        assert nav_res.status_code == 200
        assert nav_res.json()["data"]["status"] == "PAUSED"
        assert nav_res.json()["data"]["active_duration_seconds"] == 120

        tab_vis = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={"event_type": "TAB_VISIBLE", "is_fullscreen": True, "is_visible": True},
        )
        assert tab_vis.status_code == 200
        assert tab_vis.json()["data"]["status"] == "PAUSED"

        # Verify 0 exit attempts consumed across all violation events
        ov_mid = client.get("/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)).json()["data"]
        assert ov_mid["exits_used"] == 0
        assert ov_mid["exits_remaining"] == 3

        # Explicit confirm_exit=False is rejected (422)
        unconfirmed = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/exit",
            headers=_auth(tok_stu),
            json={"confirm_exit": False},
        )
        assert unconfirmed.status_code == 422

        # Student explicitly resumes fullscreen & codes for 60s -> active timer accumulates 120 + 60 = 180s
        resumed = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
        )
        assert resumed.status_code == 200
        assert resumed.json()["data"]["status"] == "ACTIVE"

    with freeze_clock(datetime(2026, 12, 1, 10, 8, 0, tzinfo=IST)):
        # Explicit exit with latest draft, reason & idempotency key deducts exactly 1 attempt
        draft_v1 = "class Solution:\n    def solve(self): return 7\n"
        ex1 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/exit",
            headers=_auth(tok_stu),
            json={
                "confirm_exit": True,
                "language": "python3",
                "source_code": draft_v1,
                "reason": "restriction_window_blur_confirmed_exit",
                "idempotency_key": "exit-strict-1",
            },
        )
        assert ex1.status_code == 200, ex1.text
        ex1_data = ex1.json()["data"]
        assert ex1_data["exits_used"] == 1
        assert ex1_data["exits_remaining"] == 2
        assert ex1_data["session_history"][0]["active_duration_seconds"] == 180
        assert ex1_data["session_history"][0]["drafts"]["python3"] == draft_v1
        ev_types = [ev["event_type"] for ev in ex1_data["session_history"][0]["events"]]
        assert "WINDOW_BLUR" in ev_types
        assert "WINDOW_FOCUS" in ev_types
        assert "NAVIGATION_ATTEMPT" in ev_types
        assert "EXIT_CONFIRMED" in ev_types

        # Start session 2 -> draft carried over -> submit code -> admin accepts -> /exit CANNOT deduct attempt
        sess2 = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "python3"},
        ).json()["data"]
        assert sess2["session_number"] == 2
        assert sess2["drafts"]["python3"] == draft_v1

        sub_res = client.post(
            f"/api/v1/student/arena/sessions/{sess2['id']}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": draft_v1, "idempotency_key": "sub-strict-2"},
        )
        assert sub_res.status_code == 201
        sub_id = sub_res.json()["data"]["id"]

        acc = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers=_auth(adm_tok),
            json={},
        )
        assert acc.status_code == 200

        # Trying to exit or re-enter an already accepted challenge MUST fail 409 & never deduct exit!
        ex_after_accept = client.post(
            f"/api/v1/student/arena/sessions/{sess2['id']}/exit",
            headers=_auth(tok_stu),
            json={"confirm_exit": True},
        )
        assert ex_after_accept.status_code == 409

        ov_done = client.get("/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)).json()["data"]
        assert ov_done["arena_status"] == "COMPLETED_ACCEPTED"
        assert ov_done["exits_used"] == 1  # Unchanged!
        assert ov_done["exits_remaining"] == 2


def test_latest_submission_only_admin_review_and_history_preservation(
    client: TestClient, db_session: Session, migrated_engine
) -> None:
    """Verify complete latest-submission-only admin review workflow:
    - V1 submitted -> appears in admin queue.
    - V2 submitted while V1 pending -> ONLY V2 in queue, V1 marked SUPERSEDED & unreviewable (409).
    - Both V1 and V2 immutable in /admin/submissions/{id}/history.
    - Admin rejects V2 -> student submits V3 -> ONLY V3 appears in queue.
    - Admin accepts V3 -> locks challenge, awards points once, blocks V4 & old versions.
    - Concurrent/duplicate submissions never leave >1 active pending or latest item, and consume 0 exits.
    """
    seed_core_reference_data(db_session)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST)):
        adm_tok = _login_admin(client)
        tok_stu, stu_id = _register_student(
            client,
            name="Latest Review Student",
            reg_no="2127240801166",
            email="latest.review@svce.ac.in",
            lc_handle="latestrev",
        )
        consent = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "python3"},
        )
        sess_id = consent.json()["data"]["id"]
        client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
        )

        # 1. Submit V1
        code_v1 = "class Solution:\n    def solve(self): return 1\n"
        r_v1 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": code_v1, "idempotency_key": "idem-v1"},
        )
        assert r_v1.status_code == 201
        v1_id = r_v1.json()["data"]["id"]

        # Admin queue contains V1
        q1 = client.get("/api/v1/admin/submissions", headers=_auth(adm_tok)).json()["data"]
        assert q1["total"] == 1
        assert q1["items"][0]["id"] == v1_id
        assert q1["items"][0]["attempt_number"] == 1

        # 2. Duplicate V1 retry returns identical V1 without extra row
        r_v1_dup = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": code_v1, "idempotency_key": "idem-v1"},
        )
        assert r_v1_dup.status_code == 201
        assert r_v1_dup.json()["data"]["id"] == v1_id

        # 3. Submit V2 while V1 still pending -> V1 SUPERSEDED, queue shows ONLY V2
        code_v2 = "class Solution:\n    def solve(self): return 2\n"
        r_v2 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "cpp", "source_code": code_v2, "idempotency_key": "idem-v2"},
        )
        assert r_v2.status_code == 201
        v2_id = r_v2.json()["data"]["id"]
        assert r_v2.json()["data"]["attempt_number"] == 2
        assert r_v2.json()["data"]["is_latest"] is True

        q2 = client.get("/api/v1/admin/submissions", headers=_auth(adm_tok)).json()["data"]
        assert q2["total"] == 1
        assert len(q2["items"]) == 1
        assert q2["items"][0]["id"] == v2_id
        assert q2["items"][0]["programming_language"] == "cpp"
        assert q2["items"][0]["source_code"] == code_v2
        assert q2["items"][0]["version_count"] == 2
        assert q2["items"][0]["is_latest"] is True

        # Admin dashboard counts strictly 1 latest pending submission (never 2!)
        adm_dash = client.get("/api/v1/admin/dashboard", headers=_auth(adm_tok)).json()["data"]
        assert adm_dash["pending_submissions"] == 1
        assert len(adm_dash["recent_submissions"]) == 1
        assert adm_dash["recent_submissions"][0]["id"] == v2_id

        # Admin CANNOT accept or reject superseded V1
        assert (
            client.post(
                f"/api/v1/admin/submissions/{v1_id}/accept",
                headers=_auth(adm_tok),
                json={},
            ).status_code
            == 409
        )
        assert (
            client.post(
                f"/api/v1/admin/submissions/{v1_id}/reject",
                headers=_auth(adm_tok),
                json={"rejection_reason": "Trying old version"},
            ).status_code
            == 409
        )

        # Full immutable history preserves V2 and superseded V1
        hist = client.get(
            f"/api/v1/admin/submissions/{v2_id}/history", headers=_auth(adm_tok)
        ).json()["data"]
        assert [h["attempt_number"] for h in hist] == [2, 1]
        assert hist[0]["verification_status"] == "PENDING_REVIEW"
        assert hist[1]["verification_status"] == "SUPERSEDED"
        assert hist[1]["superseded_by_id"] == v2_id
        assert hist[1]["source_code"] == code_v1
        assert hist[1]["programming_language"] == "python3"

        # 4. Admin rejects V2 -> student can submit V3 -> ONLY V3 appears in queue
        rej_v2 = client.post(
            f"/api/v1/admin/submissions/{v2_id}/reject",
            headers=_auth(adm_tok),
            json={"rejection_reason": "Wrong output on sample 2"},
        )
        assert rej_v2.status_code == 200

        code_v3 = "class Solution:\n    def solve(self): return 42\n"
        r_v3 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": code_v3, "idempotency_key": "idem-v3"},
        )
        assert r_v3.status_code == 201
        v3_id = r_v3.json()["data"]["id"]

        q3 = client.get("/api/v1/admin/submissions", headers=_auth(adm_tok)).json()["data"]
        assert q3["total"] == 1
        assert q3["items"][0]["id"] == v3_id
        assert q3["items"][0]["version_count"] == 3

        # 5. Admin accepts V3 -> locks challenge, awards points once, blocks V4 & historical versions
        acc_v3 = client.post(
            f"/api/v1/admin/submissions/{v3_id}/accept",
            headers=_auth(adm_tok),
            json={"reviewer_note": "Clean AC"},
        )
        assert acc_v3.status_code == 200
        assert acc_v3.json()["data"]["awarded_difficulty_points"] > 0

        r_v4 = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/submit",
            headers=_auth(tok_stu),
            json={"language": "python3", "source_code": "return 99"},
        )
        assert r_v4.status_code == 409

        # Superseded/rejected historical versions stay un-acceptable after lock
        assert (
            client.post(
                f"/api/v1/admin/submissions/{v1_id}/accept",
                headers=_auth(adm_tok),
                json={},
            ).status_code
            == 409
        )

        # Zero exit attempts consumed across all replacements!
        ov_final = client.get(
            "/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)
        ).json()["data"]
        assert ov_final["exits_used"] == 0
        assert ov_final["exits_remaining"] == 3
        assert ov_final["arena_status"] == "COMPLETED_ACCEPTED"

        # 6. Concurrent submissions on Day 2 MUST leave strictly 1 latest/pending row
        with freeze_clock(datetime(2026, 12, 2, 11, 0, 0, tzinfo=IST)):
            sess2_id = client.post(
                "/api/v1/student/arena/challenges/dec-day-2/consent",
                headers=_auth(tok_stu),
                json={"accepted_rules": True, "preferred_language": "python3"},
            ).json()["data"]["id"]

            SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=migrated_engine,
                expire_on_commit=False,
            )
            now_dt = datetime(2026, 12, 2, 11, 5, 0, tzinfo=IST)

            from app.schemas.arena import ArenaSubmitCodeRequest
            from app.services.arena_service import submit_arena_solution

            def _submit_concurrent(idx: int) -> int:
                s = SessionLocal()
                try:
                    stu = s.get(Student, stu_id)
                    submit_arena_solution(
                        s,
                        student=stu,
                        session_id=sess2_id,
                        payload=ArenaSubmitCodeRequest(
                            language="python3",
                            source_code=f"class Solution:\n    pass # {idx}\n",
                            idempotency_key=f"conc-sub-{idx}",
                        ),
                        now_utc=now_dt,
                    )
                    return 201
                except Exception as exc:
                    return getattr(exc, "status_code", 500)
                finally:
                    s.close()

            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(_submit_concurrent, range(2)))

            db_session.expire_all()
            day2_subs = list(
                db_session.scalars(
                    select(Submission).where(
                        Submission.student_id == stu_id,
                        Submission.competition_day == 2,
                    )
                ).all()
            )
            assert len([x for x in day2_subs if x.status == "pending"]) == 1
            assert len([x for x in day2_subs if x.is_latest]) == 1


def test_strict_exit_confirmation_cancel_bursts_and_db_failure_rollback(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    """Verify strict exit confirmation invariants:
    - Interruption events pause timer cleanly without deducting attempts.
    - Rejecting exit (EXIT_CANCELLED + enter-fullscreen) resumes active coding with 0 deductions.
    - Backend DB commit failure during /exit rolls back atomically with 0 attempt deductions.
    - Confirmed exit + duplicate idempotent retries deduct strictly 1 attempt and save draft/reason.
    """
    from sqlalchemy.exc import OperationalError
    from app.models.coding_session import CodingSessionEvent

    seed_core_reference_data(db_session)
    _seed_admin(db_session)

    with freeze_clock(datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST)):
        tok_stu, stu_id = _register_student(
            client,
            name="Strict Exit Tester",
            reg_no="2127240801199",
            email="strict.exit@svce.ac.in",
            lc_handle="strictexit",
        )
        consent = client.post(
            "/api/v1/student/arena/challenges/dec-day-1/consent",
            headers=_auth(tok_stu),
            json={"accepted_rules": True, "preferred_language": "python3"},
        )
        assert consent.status_code == 200
        sess_id = consent.json()["data"]["id"]

        fs = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
        )
        assert fs.status_code == 200
        assert fs.json()["data"]["status"] == "ACTIVE"

    # Active 90s, then Escape / FULLSCREEN_EXIT + burst TAB_HIDDEN / WINDOW_BLUR -> pauses immediately, 0 exits consumed
    with freeze_clock(datetime(2026, 12, 1, 10, 1, 30, tzinfo=IST)):
        ev_fs = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={
                "event_type": "FULLSCREEN_EXIT",
                "is_fullscreen": False,
                "is_visible": True,
                "metadata": {"source": "escape_key"},
            },
        )
        assert ev_fs.status_code == 200
        assert ev_fs.json()["data"]["status"] == "PAUSED"
        assert ev_fs.json()["data"]["active_duration_seconds"] == 90

        for ev_name in ("TAB_HIDDEN", "WINDOW_BLUR", "NAVIGATION_ATTEMPT"):
            r_ev = client.post(
                f"/api/v1/student/arena/sessions/{sess_id}/events",
                headers=_auth(tok_stu),
                json={"event_type": ev_name, "is_fullscreen": False, "is_visible": False},
            )
            assert r_ev.status_code == 200
            assert r_ev.json()["data"]["status"] == "PAUSED"

    # Reject exit (Continue Coding): EXIT_CANCELLED + enter-fullscreen 30s later -> active_duration remains 90s, exits_used=0
    with freeze_clock(datetime(2026, 12, 1, 10, 2, 0, tzinfo=IST)):
        cancel_ev = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/events",
            headers=_auth(tok_stu),
            json={
                "event_type": "EXIT_CANCELLED",
                "is_fullscreen": True,
                "is_visible": True,
                "metadata": {"trigger": "FULLSCREEN_EXIT"},
            },
        )
        assert cancel_ev.status_code == 200

        resume_res = client.post(
            f"/api/v1/student/arena/sessions/{sess_id}/enter-fullscreen",
            headers=_auth(tok_stu),
        )
        assert resume_res.status_code == 200
        assert resume_res.json()["data"]["status"] == "ACTIVE"
        assert resume_res.json()["data"]["active_duration_seconds"] == 90

        ov_mid = client.get(
            "/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)
        ).json()["data"]
        assert ov_mid["exits_used"] == 0
        assert ov_mid["exits_remaining"] == 3

    # Active 45s more -> total active should become 135s, then simulate DB commit failure on /exit -> 0 attempt deducted
    with freeze_clock(datetime(2026, 12, 1, 10, 2, 45, tzinfo=IST)):
        idem_key = "strict-exit-idem-1"
        student_obj = db_session.get(Student, stu_id)
        original_commit = db_session.commit

        def _failing_commit():
            raise OperationalError("COMMIT", {}, Exception("Simulated DB failure"))

        monkeypatch.setattr(db_session, "commit", _failing_commit)
        import pytest

        with pytest.raises(OperationalError):
            exit_arena_session(
                db_session,
                student=student_obj,
                session_id=sess_id,
                payload=ArenaExitRequest(
                    confirm_exit=True,
                    language="python3",
                    source_code="def solve():\n    return 123\n",
                    reason="restriction_fullscreen_exit_confirmed_exit",
                    idempotency_key=idem_key,
                ),
                now_utc=datetime(2026, 12, 1, 10, 2, 45, tzinfo=IST),
            )
        db_session.rollback()
        monkeypatch.setattr(db_session, "commit", original_commit)

        ov_after_err = client.get(
            "/api/v1/student/arena/challenges/dec-day-1", headers=_auth(tok_stu)
        ).json()["data"]
        assert ov_after_err["exits_used"] == 0
        assert ov_after_err["exits_remaining"] == 3

        # Student retries Exit and Consume Attempt cleanly + duplicate HTTP retry -> strictly 1 attempt consumed
        for _ in range(2):
            ex_res = client.post(
                f"/api/v1/student/arena/sessions/{sess_id}/exit",
                headers=_auth(tok_stu),
                json={
                    "confirm_exit": True,
                    "language": "python3",
                    "source_code": "def solve():\n    return 123\n",
                    "reason": "restriction_fullscreen_exit_confirmed_exit",
                    "idempotency_key": idem_key,
                },
            )
            assert ex_res.status_code == 200
            data = ex_res.json()["data"]
            assert data["exits_used"] == 1
            assert data["exits_remaining"] == 2
            assert data["arena_status"] == "INSTRUCTIONS_PENDING"

        db_session.expire_all()
        sess_row = db_session.get(CodingSession, sess_id)
        assert sess_row is not None
        assert sess_row.status == "EXITED_UNSUCCESSFUL"
        assert sess_row.exit_slot == 1
        assert sess_row.active_duration_seconds == 135
        assert sess_row.drafts_json["python3"] == "def solve():\n    return 123\n"

        events = list(
            db_session.scalars(
                select(CodingSessionEvent).where(CodingSessionEvent.session_id == sess_id)
            ).all()
        )
        event_types = [e.event_type for e in events]
        assert "EXIT_CANCELLED" in event_types
        assert event_types.count("EXIT_CONFIRMED") == 1
        confirmed_ev = [e for e in events if e.event_type == "EXIT_CONFIRMED"][0]
        assert confirmed_ev.metadata_json["reason"] == "restriction_fullscreen_exit_confirmed_exit"
        assert confirmed_ev.metadata_json["idempotency_key"] == idem_key




