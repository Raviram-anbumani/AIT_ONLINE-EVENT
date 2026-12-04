"""Tests for Excel template generation, bulk upload preview/commit, rollback safety, and student sync."""

from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.core.time_ist import IST
from app.db.base import Base
from app.db.seed import seed_core_reference_data
from app.db.session import get_db
from app.main import app
from app.models.admin import Admin
from app.models.audit_log import AuditLog
from app.models.challenge import Challenge
from app.models.competition import CompetitionSettings
from app.models.submission import Submission
from tests.test_student_competition import _create_student_and_login, freeze_clock

from app.services.admin_excel_service import ALL_CANONICAL_COLUMNS

HEADERS = list(ALL_CANONICAL_COLUMNS)


def _make_xlsx(rows: list[list[object]], headers: list[str] | None = HEADERS, sheet_name: str = "Problems") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name
    if headers is not None:
        ws.append(headers)
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _valid_problem_rows(count: int, *, offset: int = 1) -> list[list[object]]:
    diffs = ["Easy", "Medium", "Hard"]
    rows = []
    for i in range(offset, offset + count):
        rows.append(
            [
                f"Sample Problem {i}",
                diffs[(i - 1) % 3],
                f"https://leetcode.com/problems/sample-problem-{i}/",
                f"Solve sample problem {i} concisely.",
                f"Input for {i}",
                f"Output for {i}",
                f"1 <= n <= 10^5",
                f"n = {i}",
                f"{i}",
                f"Explanation {i}",
                "C, C++, Java, Python 3, JavaScript",
                "/* C */",
                "// C++",
                "// Java",
                "class Solution:\n    pass",
                "// JS",
                f"Club note {i}",
            ]
        )
    return rows


def _setup_clean_env(db_session: Session, start_s: str, end_s: str, client: TestClient) -> tuple[str, str]:
    seed_core_reference_data(db_session)
    # Remove default seeded challenges so clean import scenarios start from empty schedule
    db_session.query(Challenge).delete()
    comp = db_session.scalar(select(CompetitionSettings))
    assert comp is not None
    start_d = date.fromisoformat(start_s)
    end_d = date.fromisoformat(end_s)
    comp.start_date = start_d
    comp.end_date = end_d
    comp.conclusion_date = end_d + timedelta(days=1)
    comp.event_status = "active"

    admin = Admin(
        id="adm-excel-super",
        name="Excel Admin",
        email="adminofait@svce.ac.in",
        password_hash=hash_password("ait2026"),
        role="super_admin",
        title="Event Admin",
        department="AIT",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()

    _, stu_tok = _create_student_and_login(
        client,
        db_session,
        student_id="stu-excel-1",
        email="2024it0101@svce.ac.in",
        reg_no="2127240801101",
        leetcode_username="excel_stu1",
    )
    adm_tok = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "adminofait@svce.ac.in", "password": "ait2026"},
    ).json()["data"]["tokens"]["access_token"]
    return adm_tok, stu_tok


def test_excel_template_download_and_no_auto_db_insert(
    client: TestClient, db_session: Session
) -> None:
    adm_tok, _ = _setup_clean_env(db_session, "2026-11-29", "2026-12-11", client)

    res = client.get(
        "/api/v1/admin/challenges/excel-template",
        headers={"Authorization": f"Bearer {adm_tok}"},
    )
    assert res.status_code == 200
    assert "spreadsheetml" in res.headers["content-type"]

    wb = load_workbook(BytesIO(res.content))
    assert "Problems" in wb.sheetnames
    assert "Instructions" in wb.sheetnames
    ws = wb["Problems"]
    got_headers = [ws.cell(row=1, column=i).value for i in range(1, len(HEADERS) + 1)]
    assert got_headers == HEADERS
    assert len(got_headers) == 17
    assert ws.freeze_panes == "A2"
    assert db_session.scalar(select(func.count(Challenge.id))) == 0


def test_excel_upload_13_days_10_problems_20_problems_and_1_day(
    client: TestClient, db_session: Session
) -> None:
    adm_tok, stu_tok = _setup_clean_env(db_session, "2026-11-29", "2026-12-11", client)

    with freeze_clock(datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST)):
        # Case A: 13-day competition (29 Nov..11 Dec) with 10 problems
        xlsx_10 = _make_xlsx(_valid_problem_rows(10))
        prev_res = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("ten.xlsx", xlsx_10, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert prev_res.status_code == 200
        p = prev_res.json()["data"]
        assert p["total_competition_days"] == 13
        assert p["valid_problems_detected"] == 10
        assert p["problems_to_schedule"] == 10
        assert p["remaining_empty_slots"] == 3
        assert p["extra_problems_skipped"] == 0
        assert p["can_commit_cleanly"] is True
        assert p["rows"][0]["competition_date"] == "2026-11-29"
        assert p["rows"][1]["competition_date"] == "2026-11-30"
        assert p["rows"][2]["competition_date"] == "2026-12-01"
        assert p["rows"][9]["competition_date"] == "2026-12-08"

        # Preview must not mutate database
        assert db_session.scalar(select(func.count(Challenge.id))) == 0

        # Commit 10 problems
        commit_res = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("ten.xlsx", xlsx_10, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "cancel", "skip_invalid_rows": "false"},
        )
        assert commit_res.status_code == 201
        cdata = commit_res.json()["data"]
        assert cdata["imported_count"] == 10
        assert cdata["remaining_empty_slots"] == 3
        assert cdata["pooled_count"] == 0
        assert (
            "Assigned 10 problem(s) to schedule, queued 0 to Problem Pool. 3 competition day(s) remain missing/unassigned."
            == cdata["summary_message"]
        )
        assert db_session.scalar(select(func.count(Challenge.id))) == 10

        # Student sees Day 1-3 (active/past) and Day 4-10 strictly locked/hidden; Days 11-13 missing without LeetCode exposure
        cal = client.get(
            "/api/v1/student/calendar",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert cal["total_days"] == 13
        by_day = {d["day_number"]: d for d in cal["days"]}
        assert by_day[1]["date"] == "2026-11-29"
        assert by_day[3]["challenge"]["title"] == "Sample Problem 3"  # Today is Dec 1 = Day 3
        assert "leetcode_url" not in by_day[3]["challenge"]
        assert by_day[4]["is_locked"] is True
        assert by_day[4]["challenge"] is None  # Future confidentiality preserved
        assert by_day[11]["state"] == "Upcoming"
        assert by_day[11]["is_locked"] is True

        today = client.get(
            "/api/v1/student/challenges/today",
            headers={"Authorization": f"Bearer {stu_tok}"},
        ).json()["data"]
        assert today["challenge"]["title"] == "Sample Problem 3"
        assert "leetcode_url" not in today["challenge"]

        # Audit log recorded
        audit = db_session.scalar(
            select(AuditLog).where(AuditLog.action == "CHALLENGES_BULK_IMPORTED")
        )
        assert audit is not None

        # Case B: Repeated upload detects conflicts & does not duplicate
        repeat_res = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("ten.xlsx", xlsx_10, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "cancel"},
        )
        assert repeat_res.status_code == 409

        # Case C: Clear & upload 20 problems into 13-day competition -> schedules First 13, queues remaining 7 to Pool
        db_session.query(Challenge).delete()
        db_session.commit()
        xlsx_20 = _make_xlsx(_valid_problem_rows(20))
        prev_20 = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("twenty.xlsx", xlsx_20, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).json()["data"]
        assert prev_20["valid_problems_detected"] == 20
        assert prev_20["problems_to_schedule"] == 13
        assert prev_20["pooled_count"] == 7
        assert prev_20["remaining_empty_slots"] == 0

        com_20 = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("twenty.xlsx", xlsx_20, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "cancel"},
        )
        assert com_20.status_code == 201
        assert com_20.json()["data"]["imported_count"] == 13
        assert com_20.json()["data"]["pooled_count"] == 7
        assert db_session.scalar(select(func.count(Challenge.id)).where(Challenge.schedule_status == "scheduled")) == 13
        assert db_session.scalar(select(func.count(Challenge.id)).where(Challenge.schedule_status == "pool")) == 7

        # Case D: 1-day competition with 5 problems -> schedules Day 1 cleanly & queues 4 to Pool
        db_session.query(Challenge).delete()
        comp = db_session.scalar(select(CompetitionSettings))
        comp.start_date = date(2026, 12, 1)
        comp.end_date = date(2026, 12, 1)
        comp.conclusion_date = date(2026, 12, 2)
        db_session.commit()

        com_1 = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("five.xlsx", _make_xlsx(_valid_problem_rows(5)), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "cancel"},
        )
        assert com_1.status_code == 201
        assert com_1.json()["data"]["imported_count"] == 1
        assert com_1.json()["data"]["pooled_count"] == 4


def test_excel_cross_year_blank_rows_validation_and_non_shifting(
    client: TestClient, db_session: Session
) -> None:
    adm_tok, _ = _setup_clean_env(db_session, "2026-12-28", "2027-01-03", client)  # 7 days across year boundary

    with freeze_clock(datetime(2026, 12, 20, 9, 0, 0, tzinfo=IST)):
        # Blank rows ignored cleanly; cross-year dates resolved sequentially
        simple_headers = [
            "Problem Title",
            "LeetCode Problem URL",
            "Difficulty",
            "Topic / Pattern",
            "Student-Visible Summary",
            "Internal Club Notes",
        ]
        rows_with_blanks = [
            ["Two Sum", "https://leetcode.com/problems/two-sum/", "Easy", "Hash Table", "Find indices adding to target.", ""],
            [None, None, None, None, None, None],
            ["   ", "", "", "", "", ""],
            ["3Sum", "https://leetcode.com/problems/3sum/", "Medium", "Two Pointers", "Find triplets summing to 0.", ""],
            ["Jump Game", "https://leetcode.com/problems/jump-game/", "Medium", "", "Reach last index.", ""],
            ["Merge Intervals", "https://leetcode.com/problems/merge-intervals/", "Medium", "", "Merge overlapping ranges.", ""],
            ["Word Break", "https://leetcode.com/problems/word-break/", "Medium", "", "Segment string by dictionary.", ""],
            ["Edit Distance", "https://leetcode.com/problems/edit-distance/", "Hard", "", "Minimum edit operations.", ""],
        ]
        prev = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("blanks.xlsx", _make_xlsx(rows_with_blanks, headers=simple_headers), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).json()["data"]
        assert prev["blank_rows_ignored"] == 2
        assert prev["valid_problems_detected"] == 6
        assert [r["competition_date"] for r in prev["rows"]] == [
            "2026-12-28",
            "2026-12-29",
            "2026-12-30",
            "2026-12-31",
            "2027-01-01",
            "2027-01-02",
        ]

        # Invalid rows skipped cleanly under First-N valid ordering:
        # Row 2 (Two Sum) -> Day 1; Rows 3..7 invalid; Row 8 (Valid Row 8) -> Day 2!
        bad_rows = [
            ["Two Sum", "https://leetcode.com/problems/two-sum/", "Easy", "", "Two sum desc.", ""],  # Row 2 -> Day 1
            ["", "https://leetcode.com/problems/3sum/", "Medium", "", "Missing title.", ""],  # Row 3 -> Invalid
            ["Duplicate", "https://leetcode.com/problems/two-sum/", "Easy", "", "Dup URL.", ""],  # Row 4 -> Invalid
            ["Bad Diff", "https://leetcode.com/problems/bad-diff/", "Extreme", "", "Bad difficulty.", ""],  # Row 5 -> Invalid
            ["Bad URL", "http://example.com/foo", "Hard", "", "Invalid URL.", ""],  # Row 6 -> Invalid
            ["Missing URL", "", "Hard", "", "Desc present.", ""],  # Row 7 -> Invalid (missing URL)
            ["Valid Row 8", "https://leetcode.com/problems/valid-row-eight/", "Hard", "", "Valid problem description.", ""],  # Row 8 -> Day 2!
        ]
        bad_xlsx = _make_xlsx(bad_rows, headers=simple_headers)
        bad_prev = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("bad.xlsx", bad_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).json()["data"]
        assert bad_prev["invalid_in_window_count"] == 5
        assert bad_prev["can_commit_cleanly"] is False
        # First-N assignment skips invalid rows cleanly and maps the 2nd valid problem to Day 2 (2026-12-29)
        assert bad_prev["rows"][6]["competition_day"] == 2
        assert bad_prev["rows"][6]["competition_date"] == "2026-12-29"
        assert "Row 5: Difficulty must be Easy, Medium or Hard." in bad_prev["rows"][3]["errors"]

        # Blocked by default on commit when invalid rows exist without skip flag
        blocked = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("bad.xlsx", bad_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "cancel", "skip_invalid_rows": "false"},
        )
        assert blocked.status_code == 422
        assert db_session.scalar(select(func.count(Challenge.id))) == 0

        # Explicit skip_invalid_rows=True packs first 2 valid problems cleanly onto Days [1, 2]
        skipped_commit = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("bad.xlsx", bad_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "cancel", "skip_invalid_rows": "true"},
        )
        assert skipped_commit.status_code == 201
        assert skipped_commit.json()["data"]["scheduled_days"] == [1, 2]


def test_excel_conflicts_protected_submissions_malformed_and_rollback(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    adm_tok, _ = _setup_clean_env(db_session, "2026-12-01", "2026-12-05", client)

    with freeze_clock(datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)):
        # Create Day 1 (with submission -> protected) and Day 3 (future unsubmitted -> replaceable)
        ch1 = Challenge(
            id="dec-day-1",
            day_number=1,
            challenge_date=date(2026, 12, 1),
            title="Existing Day 1",
            leetcode_number=1,
            slug="existing-day-1",
            leetcode_url="https://leetcode.com/problems/existing-day-1/",
            difficulty="Easy",
            topic="Arrays",
            estimated_time="20 min",
            summary="Existing Day 1 summary.",
            hint="",
            schedule_status="scheduled",
        )
        ch3 = Challenge(
            id="dec-day-3",
            day_number=3,
            challenge_date=date(2026, 12, 3),
            title="Existing Day 3",
            leetcode_number=3,
            slug="existing-day-3",
            leetcode_url="https://leetcode.com/problems/existing-day-3/",
            difficulty="Medium",
            topic="DP",
            estimated_time="25 min",
            summary="Existing Day 3 summary.",
            hint="",
            schedule_status="scheduled",
        )
        db_session.add_all([ch1, ch3])
        db_session.flush()
        db_session.add(
            Submission(
                id="sub-protected-1",
                student_id="stu-excel-1",
                challenge_id="dec-day-1",
                competition_day=1,
                leetcode_username="excel_stu1",
                submission_url="https://leetcode.com/problems/existing-day-1/submissions/9001/",
                leetcode_submission_id="9001",
                status="accepted",
                submitted_at=datetime(2026, 12, 1, 8, 30, 0, tzinfo=IST),
                within_window=True,
                attempt_number=1,
            )
        )
        db_session.commit()

        # Malformed file & bad extension & empty workbook checks
        bad_ext = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("bad.csv", b"a,b,c\n1,2,3", "text/csv")},
        )
        assert bad_ext.status_code == 400

        corrupt = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("corrupt.xlsx", b"not-a-zip-xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert corrupt.status_code == 400

        empty_xlsx = _make_xlsx([])
        empty_prev = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("empty.xlsx", empty_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert empty_prev.status_code == 200
        assert empty_prev.json()["data"]["can_commit_cleanly"] is False

        bad_headers_xlsx = _make_xlsx([["A", "B", "C"]], headers=["Wrong Col", "LeetCode Problem URL", "Difficulty"])
        bad_hdr_prev = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("hdr.xlsx", bad_headers_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert bad_hdr_prev.status_code == 200
        assert len(bad_hdr_prev.json()["data"]["workbook_errors"]) > 0

        # Upload 4 problems covering Day 1 (protected), Day 2 (open), Day 3 (replaceable future conflict), Day 4 (open)
        xlsx_4 = _make_xlsx(_valid_problem_rows(4, offset=21))
        prev_4 = client.post(
            "/api/v1/admin/challenges/bulk-upload/preview",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("four.xlsx", xlsx_4, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).json()["data"]
        assert prev_4["conflicts_count"] == 2
        assert prev_4["protected_conflicts_count"] == 1
        assert prev_4["replaceable_conflicts_count"] == 1

        # replace_future MUST reject cleanly when any protected conflict exists
        repl_blocked = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("four.xlsx", xlsx_4, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "replace_future"},
        )
        assert repl_blocked.status_code == 409
        assert db_session.scalar(select(func.count(Challenge.id))) == 2  # Zero partial writes

        # skip_conflicts preserves Day 1 and Day 3 and schedules Day 2 and Day 4
        skip_ok = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("four.xlsx", xlsx_4, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "skip_conflicts"},
        )
        assert skip_ok.status_code == 201
        assert skip_ok.json()["data"]["scheduled_days"] == [2, 4]
        assert db_session.get(Challenge, "dec-day-1").title == "Existing Day 1"
        assert db_session.get(Challenge, "dec-day-3").title == "Existing Day 3"

        # DB failure rollback test on Day 5
        db_session.query(Challenge).filter(Challenge.day_number >= 2).delete()
        db_session.commit()

        def _boom(*_args, **_kwargs):
            raise OperationalError("COMMIT", {}, Exception("simulated disk error"))

        monkeypatch.setattr(db_session, "commit", _boom)
        rollback_xlsx = _make_xlsx(_valid_problem_rows(3, offset=40))
        # Use conflict_mode=skip_conflicts so Day 1 is skipped and Day 2-3 fail on DB commit
        fail_res = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("boom.xlsx", rollback_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "skip_conflicts"},
        )
        assert fail_res.status_code == 500
        monkeypatch.undo()
        assert db_session.scalar(select(func.count(Challenge.id))) == 1  # Rolled back cleanly


def test_excel_replace_future_and_restart_persistence(tmp_path: Path) -> None:
    """Verify explicit replace_future updates unsubmitted future slots and persists across engine restart."""
    db_file = tmp_path / "excel_restart.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    engine1 = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine1)
    Session1 = sessionmaker(autocommit=False, autoflush=False, bind=engine1)
    with Session1() as db:
        seed_core_reference_data(db)
        db.query(Challenge).delete()
        comp = db.scalar(select(CompetitionSettings))
        comp.start_date = date(2026, 12, 5)
        comp.end_date = date(2026, 12, 10)
        comp.conclusion_date = date(2026, 12, 11)
        db.add(
            Admin(
                id="adm-ex-r",
                name="Excel Restart Admin",
                email="adminofait@svce.ac.in",
                password_hash=hash_password("ait2026"),
                role="super_admin",
                title="Event Admin",
                department="AIT",
                is_active=True,
            )
        )
        db.add(
            Challenge(
                id="dec-day-1",
                day_number=1,
                challenge_date=date(2026, 12, 5),
                title="Old Future Day 1",
                leetcode_number=1,
                slug="old-future-day-1",
                leetcode_url="https://leetcode.com/problems/old-future-day-1/",
                difficulty="Easy",
                topic="Arrays",
                estimated_time="20 min",
                summary="Old summary",
                hint="",
                schedule_status="scheduled",
            )
        )
        db.commit()

    def override_db_1():
        db = Session1()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db_1
    try:
        with TestClient(app) as client1:
            with freeze_clock(datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)):  # Pre-season so Day 1..6 are future
                adm_tok = client1.post(
                    "/api/v1/auth/admin/login",
                    json={"email": "adminofait@svce.ac.in", "password": "ait2026"},
                ).json()["data"]["tokens"]["access_token"]
                client1.post(
                    "/api/v1/auth/student/register",
                    json={
                        "name": "Excel Student",
                        "reg_no": "2127240801155",
                        "email": "2024it0155@svce.ac.in",
                        "college": "SVCE",
                        "department": "IT",
                        "year": "Third Year",
                        "leetcode_username": "exstu155",
                        "password": "StrongPassword123!",
                        "confirm_password": "StrongPassword123!",
                    },
                )
                xlsx_replace = _make_xlsx(_valid_problem_rows(3, offset=101))
                repl_res = client1.post(
                    "/api/v1/admin/challenges/bulk-upload/commit",
                    headers={"Authorization": f"Bearer {adm_tok}"},
                    files={"file": ("repl.xlsx", xlsx_replace, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                    data={"conflict_mode": "replace_future"},
                )
                assert repl_res.status_code == 201
                assert repl_res.json()["data"]["replaced_count"] == 1
                assert repl_res.json()["data"]["created_count"] == 2
    finally:
        app.dependency_overrides.clear()
        engine1.dispose()

    engine2 = create_engine(db_url, connect_args={"check_same_thread": False})
    Session2 = sessionmaker(autocommit=False, autoflush=False, bind=engine2)

    def override_db_2():
        db = Session2()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db_2
    try:
        with TestClient(app) as client2:
            with freeze_clock(datetime(2026, 12, 5, 10, 0, 0, tzinfo=IST)):  # Day 1 active!
                stu_tok = client2.post(
                    "/api/v1/auth/student/login",
                    json={"identifier": "2024it0155@svce.ac.in", "password": "StrongPassword123!"},
                ).json()["data"]["tokens"]["access_token"]
                today = client2.get(
                    "/api/v1/student/challenges/today",
                    headers={"Authorization": f"Bearer {stu_tok}"},
                ).json()["data"]
                assert today["challenge"]["title"] == "Sample Problem 101"
                cal = client2.get(
                    "/api/v1/student/calendar",
                    headers={"Authorization": f"Bearer {stu_tok}"},
                ).json()["data"]
                assert cal["total_days"] == 6
                assert cal["days"][0]["date"] == "2026-12-05"
                assert cal["days"][1]["is_locked"] is True
                assert cal["days"][1]["challenge"] is None
    finally:
        app.dependency_overrides.clear()
        engine2.dispose()


def test_excel_partial_fill_overflow_pool_and_no_duplicate_pool_slugs(
    client: TestClient, db_session: Session
) -> None:
    """Verify:
    1) Uploading 24 valid problems into a 30-day competition leaves 6 unassigned slots (`missing_challenge_slots == 6`).
    2) Uploading overflow rows places extras into the Problem Pool cleanly.
    3) Re-uploading an overlapping file skips duplicate slugs in the Pool instead of inserting duplicates.
    """
    seed_core_reference_data(db_session, include_challenges=False)
    adm = Admin(
        id="adm-ex-pool",
        name="Excel Pool Admin",
        email="adminofait@svce.ac.in",
        password_hash=hash_password("ait2026"),
        role="super_admin",
        title="Event Admin",
        department="AIT",
        is_active=True,
    )
    db_session.add(adm)
    db_session.commit()

    with freeze_clock(datetime(2026, 12, 1, 9, 0, 0, tzinfo=IST)):
        adm_tok = client.post(
            "/api/v1/auth/admin/login",
            json={"email": "adminofait@svce.ac.in", "password": "ait2026"},
        ).json()["data"]["tokens"]["access_token"]

        # Part A: 24 valid problems into 30-day competition
        xlsx_24 = _make_xlsx(_valid_problem_rows(24, offset=1))
        commit_24 = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("twentyfour.xlsx", xlsx_24, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "skip_conflicts"},
        )
        assert commit_24.status_code == 201, commit_24.text
        c24_data = commit_24.json()["data"]
        assert c24_data["created_count"] == 24
        assert c24_data["pooled_count"] == 0

        dash_24 = client.get(
            "/api/v1/admin/dashboard",
            headers={"Authorization": f"Bearer {adm_tok}"},
        ).json()["data"]
        assert dash_24["assigned_challenges"] == 24
        assert dash_24["missing_challenge_slots"] == 6
        assert dash_24["pool_challenges_count"] == 0

        # Part B: Upload 34-problem sheet with skip_conflicts -> Days 1-24 skipped, Days 25-30 scheduled, rows 31-34 overflow to Pool
        xlsx_34 = _make_xlsx(_valid_problem_rows(34, offset=1))
        commit_34 = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("thirtyfour.xlsx", xlsx_34, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "skip_conflicts"},
        )
        assert commit_34.status_code == 201, commit_34.text
        c34_data = commit_34.json()["data"]
        assert c34_data["scheduled_days"] == [25, 26, 27, 28, 29, 30]
        assert c34_data["pooled_count"] == 4

        dash_30 = client.get(
            "/api/v1/admin/dashboard",
            headers={"Authorization": f"Bearer {adm_tok}"},
        ).json()["data"]
        assert dash_30["assigned_challenges"] == 30
        assert dash_30["missing_challenge_slots"] == 0
        assert dash_30["pool_challenges_count"] == 4

        # Part C: Re-upload 35-problem sheet containing existing Days 1-30 + Pool 31-34 + 1 genuinely new problem (35)
        xlsx_35 = _make_xlsx(_valid_problem_rows(35, offset=1))
        # Default (skip_invalid_rows=False) blocks duplicate Pool slugs cleanly with 422
        blocked_reup = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("reupload35.xlsx", xlsx_35, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "skip_conflicts"},
        )
        assert blocked_reup.status_code == 422

        # With skip_invalid_rows=true, 31..34 already in Pool are skipped and ONLY Sample Problem 35 is added!
        commit_35 = client.post(
            "/api/v1/admin/challenges/bulk-upload/commit",
            headers={"Authorization": f"Bearer {adm_tok}"},
            files={"file": ("reupload35.xlsx", xlsx_35, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"conflict_mode": "skip_conflicts", "skip_invalid_rows": "true"},
        )
        assert commit_35.status_code == 201, commit_35.text
        reup_data = commit_35.json()["data"]
        assert reup_data["pooled_count"] == 1
        assert reup_data["skipped_invalid_count"] == 4

        pool_items = client.get(
            "/api/v1/admin/challenges/pool",
            headers={"Authorization": f"Bearer {adm_tok}"},
        ).json()["data"]
        assert len(pool_items) == 5
        assert len({item["slug"] for item in pool_items}) == 5

