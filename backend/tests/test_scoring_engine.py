"""Stage 5 tests: Automated scoring engine, time bonuses, streaks, achievements, ledger & config versioning."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.core.time_ist import IST, compute_competition_context
from app.db.seed import seed_core_reference_data
from app.db.validators import validate_time_bonus_intervals_config
from app.models.achievement import StudentAchievement
from app.models.admin import Admin
from app.models.challenge import Challenge
from app.models.competition import CompetitionSettings
from app.models.daily_login import DailyLogin
from app.models.point_transaction import PointTransaction
from app.models.scoring_config import ScoringConfig
from app.models.streak_milestone import StreakMilestoneAward
from app.models.student import Student
from app.models.submission import Submission
from app.services import points_service as points_svc_module
from app.services.points_service import (
    create_point_transaction_idempotent,
    get_student_point_breakdown,
)
from app.services.scoring_service import score_accepted_submission
from app.services.streak_service import (
    compute_accepted_streak_metrics,
    evaluate_and_award_streak_milestones,
)
from tests.test_student_competition import freeze_clock


def _create_student_and_token(
    client: TestClient,
    db_session: Session,
    *,
    student_id: str = "stu-score-1",
    email: str = "score1@svce.ac.in",
    reg_no: str = "2023SC001",
    lc_user: str = "score1_lc",
) -> tuple[Student, str]:
    stu = Student(
        id=student_id,
        name=f"Scorer {reg_no}",
        reg_no=reg_no,
        email=email,
        college="SVCE",
        department="CSE",
        year="III Year",
        leetcode_username=lc_user,
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add(stu)
    db_session.commit()
    res = client.post(
        "/api/v1/auth/student/login",
        json={"email": email, "password": "ValidPass123!"},
    )
    assert res.status_code == 200
    return stu, res.json()["data"]["tokens"]["access_token"]


def _create_super_admin_and_token(
    client: TestClient,
    db_session: Session,
    *,
    email: str = "scoreadmin@decanddash.in",
) -> tuple[Admin, str]:
    admin = Admin(
        id="adm-score-super",
        name="Score Lead",
        email=email,
        password_hash=hash_password("AdminPass123!"),
        role="super_admin",
        title="Lead",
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


def _submit_and_accept_day(
    client: TestClient,
    *,
    student_token: str,
    admin_token: str,
    day: int,
    submitted_at_ist: datetime,
    reviewed_at_ist: datetime | None = None,
    lc_sub_id: str | None = None,
) -> dict:
    sub_id_num = lc_sub_id or str(900000 + day)
    with freeze_clock(submitted_at_ist):
        sub_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {student_token}"},
            json={
                "challenge_id": f"dec-day-{day}",
                "submission_url": f"https://leetcode.com/submissions/detail/{sub_id_num}/",
            },
        )
        assert sub_res.status_code == 201, sub_res.text
        created_sub = sub_res.json()["data"]

    rev_time = reviewed_at_ist or (submitted_at_ist + timedelta(minutes=15))
    with freeze_clock(rev_time):
        acc_res = client.post(
            f"/api/v1/admin/submissions/{created_sub['id']}/accept",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert acc_res.status_code == 200, acc_res.text
        return acc_res.json()["data"]


def test_difficulty_points_and_pending_rejected_zero_and_reprocess_idempotency(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    student, stu_token = _create_student_and_token(client, db_session)
    _, admin_token = _create_super_admin_and_token(client, db_session)

    # Seed checks: Day 3 = Easy (10), Day 1 = Medium (20), Day 5 = Hard (30)
    # 1. Pending Day 1 awards 0 points
    with freeze_clock(datetime(2026, 12, 1, 10, 0, 0, tzinfo=IST)):
        p_res = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_token}"},
            json={
                "challenge_id": "dec-day-1",
                "submission_url": "https://leetcode.com/submissions/detail/100001/",
            },
        )
        assert p_res.status_code == 201
        assert get_student_point_breakdown(db_session, student_id=student.id).total_points == 0

    # 2. Rejected Day 1 awards 0 points; accepted Attempt 2 on Medium awards 20 diff + 12 (noon) = 32
    with freeze_clock(datetime(2026, 12, 1, 11, 0, 0, tzinfo=IST)):
        r_res = client.post(
            f"/api/v1/admin/submissions/{p_res.json()['data']['id']}/reject",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"rejection_reason": "Wrong solution output"},
        )
        assert r_res.status_code == 200
        assert get_student_point_breakdown(db_session, student_id=student.id).total_points == 0

    med_acc = _submit_and_accept_day(
        client,
        student_token=stu_token,
        admin_token=admin_token,
        day=1,
        submitted_at_ist=datetime(2026, 12, 1, 12, 0, 0, tzinfo=IST),
        lc_sub_id="100002",
    )
    assert med_acc["awarded_difficulty_points"] == 20
    assert med_acc["awarded_time_bonus"] == 0
    assert med_acc["scoring_config_version"] == 1

    # Easy (Day 3 outside Coding Arena -> 10 diff + 0 active time = 10)
    easy_acc = _submit_and_accept_day(
        client,
        student_token=stu_token,
        admin_token=admin_token,
        day=3,
        submitted_at_ist=datetime(2026, 12, 3, 8, 0, 0, tzinfo=IST),
        lc_sub_id="100003",
    )
    assert easy_acc["awarded_difficulty_points"] == 10
    assert easy_acc["awarded_time_bonus"] == 0

    # Hard (Day 5 outside Coding Arena -> 30 diff + 0 active time = 30)
    hard_acc = _submit_and_accept_day(
        client,
        student_token=stu_token,
        admin_token=admin_token,
        day=5,
        submitted_at_ist=datetime(2026, 12, 5, 23, 0, 0, tzinfo=IST),
        lc_sub_id="100005",
    )
    assert hard_acc["awarded_difficulty_points"] == 30
    assert hard_acc["awarded_time_bonus"] == 0

    # Reprocessing score_accepted_submission on already-accepted Hard submission awards 0 duplicates
    comp_settings = db_session.scalar(select(CompetitionSettings).limit(1))
    hard_row = db_session.get(Submission, hard_acc["id"])
    assert comp_settings is not None and hard_row is not None
    ctx = compute_competition_context(comp_settings, datetime(2026, 12, 5, 23, 15, 0, tzinfo=IST))
    before_pts = get_student_point_breakdown(db_session, student_id=student.id).total_points
    score_accepted_submission(
        db_session,
        submission=hard_row,
        comp_settings=comp_settings,
        ctx=ctx,
        awarded_at_utc=datetime(2026, 12, 5, 23, 20, 0, tzinfo=IST),
    )
    db_session.commit()
    after_pts = get_student_point_breakdown(db_session, student_id=student.id).total_points
    assert before_pts == after_pts == 60  # 20 + 10 + 30


def test_time_bonus_hourly_slots_utc_conversion_and_next_day_verification(
    client: TestClient, db_session: Session
) -> None:
    """Verify hourly bonus is removed and Coding Active-Time Bonus awards strictly from active arena solving time."""
    from app.models.coding_session import CodingSession

    seed_core_reference_data(db_session)
    student, stu_token = _create_student_and_token(
        client, db_session, student_id="stu-tb-1", email="tb@svce.ac.in", reg_no="2023TB001"
    )
    _, admin_token = _create_super_admin_and_token(client, db_session)

    # 1. Submission outside Coding Arena earns 0 hourly bonus regardless of submission hour
    legacy_acc = _submit_and_accept_day(
        client,
        student_token=stu_token,
        admin_token=admin_token,
        day=1,
        submitted_at_ist=datetime(2026, 11, 30, 18, 30, 0, tzinfo=timezone.utc),
        reviewed_at_ist=datetime(2026, 12, 2, 15, 0, 0, tzinfo=IST),
        lc_sub_id="200001",
    )
    assert legacy_acc["awarded_time_bonus"] == 0

    # 2. Coding Arena submissions award strictly by active coding seconds across all 6 default tiers,
    #    even when reviewed days later (wait time excluded).
    tier_cases = [
        (2, 600, 10),    # 10 min -> 0-15 min tier (+10)
        (3, 1200, 8),    # 20 min -> >15-30 min tier (+8)
        (4, 2400, 6),    # 40 min -> >30-45 min tier (+6)
        (5, 3300, 4),    # 55 min -> >45-60 min tier (+4)
        (6, 4500, 2),    # 75 min -> >60-90 min tier (+2)
        (7, 6000, 0),    # 100 min -> >90 min tier (0)
    ]
    for day, active_secs, expected_bonus in tier_cases:
        ch_id = f"dec-day-{day}"
        sess_id = f"sess-tier-{day}"
        db_session.add(
            CodingSession(
                id=sess_id,
                student_id=student.id,
                challenge_id=ch_id,
                competition_day=day,
                session_number=1,
                status="ACTIVE",
                rules_accepted=True,
                current_language="python3",
                active_duration_seconds=active_secs,
                total_elapsed_seconds=active_secs + 1800,
                drafts_json={"python3": "class Solution:\n    pass"},
            )
        )
        sub_id = f"sub-tier-{day}"
        sub_dt = datetime(2026, 12, day, 10, 0, 0, tzinfo=IST)
        db_session.add(
            Submission(
                id=sub_id,
                student_id=student.id,
                challenge_id=ch_id,
                competition_day=day,
                leetcode_username=student.leetcode_username,
                submission_mode="coding_arena",
                coding_session_id=sess_id,
                programming_language="python3",
                source_code="class Solution:\n    def solve(self): return 1",
                status="pending",
                submitted_at=sub_dt.astimezone(timezone.utc),
                within_window=True,
                active_solving_seconds=active_secs,
                elapsed_seconds_at_submit=active_secs + 1800,
                attempt_number=1,
            )
        )
        db_session.commit()

        # Verify delayed review (next day) does NOT alter coding active-time bonus
        with freeze_clock(sub_dt + timedelta(hours=30)):
            acc_res = client.post(
                f"/api/v1/admin/submissions/{sub_id}/accept",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={},
            )
            assert acc_res.status_code == 200, acc_res.text
            assert acc_res.json()["data"]["awarded_time_bonus"] == expected_bonus

    # Client-supplied timestamp rejected on submit
    with freeze_clock(datetime(2026, 12, 12, 12, 0, 0, tzinfo=IST)):
        tampered = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_token}"},
            json={
                "challenge_id": "dec-day-12",
                "submission_url": "https://leetcode.com/submissions/detail/200999/",
                "submitted_at": "2026-12-12T00:05:00+05:30",
            },
        )
        assert tampered.status_code == 422


def test_streaks_milestones_out_of_order_verification_and_no_duplicate_awards(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    student, stu_token = _create_student_and_token(
        client, db_session, student_id="stu-str-1", email="str@svce.ac.in", reg_no="2023ST001"
    )
    _, admin_token = _create_super_admin_and_token(client, db_session)

    # Missed/Pending/Rejected rules
    m_break = compute_accepted_streak_metrics({1, 3}, current_day=3, competition_status="active", is_window_open=True)
    assert m_break.current_streak == 1
    assert m_break.longest_streak == 1

    # Submit Days 1, 2, 3 while pending
    pending_ids = {}
    for d in (1, 2, 3):
        with freeze_clock(datetime(2026, 12, d, 9, 0, 0, tzinfo=IST)):
            res = client.post(
                "/api/v1/student/submissions",
                headers={"Authorization": f"Bearer {stu_token}"},
                json={
                    "challenge_id": f"dec-day-{d}",
                    "submission_url": f"https://leetcode.com/submissions/detail/30000{d}/",
                },
            )
            assert res.status_code == 201
            pending_ids[d] = res.json()["data"]["id"]

    # Out-of-order verification: verify Day 2 then Day 3 first, then Day 1 last!
    with freeze_clock(datetime(2026, 12, 3, 12, 0, 0, tzinfo=IST)):
        client.post(
            f"/api/v1/admin/submissions/{pending_ids[2]}/accept",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        client.post(
            f"/api/v1/admin/submissions/{pending_ids[3]}/accept",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert db_session.scalar(select(func.count(StreakMilestoneAward.id))) == 0

        # Accepting Day 1 bridges {1, 2, 3} -> triggers 3-day milestone (+5) and Consistency Rookie!
        client.post(
            f"/api/v1/admin/submissions/{pending_ids[1]}/accept",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

    ms_3 = db_session.scalar(
        select(StreakMilestoneAward).where(
            StreakMilestoneAward.student_id == student.id,
            StreakMilestoneAward.milestone_days == 3,
        )
    )
    assert ms_3 is not None and ms_3.awarded_points == 5

    # Skip Day 4 (breaks streak), reject Day 5, then verify Days 6, 7, 8 consecutively -> 3-day milestone MUST NOT award twice!
    with freeze_clock(datetime(2026, 12, 5, 10, 0, 0, tzinfo=IST)):
        rej_day5 = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_token}"},
            json={
                "challenge_id": "dec-day-5",
                "submission_url": "https://leetcode.com/submissions/detail/300005/",
            },
        ).json()["data"]["id"]
        client.post(
            f"/api/v1/admin/submissions/{rej_day5}/reject",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"rejection_reason": "Incomplete solution"},
        )

    for d in (6, 7, 8):
        _submit_and_accept_day(
            client,
            student_token=stu_token,
            admin_token=admin_token,
            day=d,
            submitted_at_ist=datetime(2026, 12, d, 9, 0, 0, tzinfo=IST),
            lc_sub_id=f"3000{d}",
        )

    assert (
        db_session.scalar(
            select(func.count(StreakMilestoneAward.id)).where(
                StreakMilestoneAward.student_id == student.id,
                StreakMilestoneAward.milestone_days == 3,
            )
        )
        == 1
    )
    assert (
        db_session.scalar(
            select(func.count(PointTransaction.id)).where(
                PointTransaction.student_id == student.id,
                PointTransaction.transaction_type == "streak_bonus",
            )
        )
        == 1
    )

    # Check 7, 15, and 30 day milestones cleanly award 15, 30, 100 and NEVER twice
    comp_settings = db_session.scalar(select(CompetitionSettings).limit(1))
    cfg = db_session.scalar(select(ScoringConfig).where(ScoringConfig.is_active.is_(True)))
    assert comp_settings is not None and cfg is not None
    evaluate_and_award_streak_milestones(
        db_session,
        student_id=student.id,
        comp_settings=comp_settings,
        scoring_config=cfg,
        longest_streak=30,
        awarded_at_utc=datetime(2026, 12, 30, 12, 0, 0, tzinfo=IST),
    )
    db_session.commit()
    breakdown = get_student_point_breakdown(db_session, student_id=student.id)
    assert breakdown.streak_bonus_points == 5 + 15 + 30 + 100


def test_achievements_student_dashboard_summary_and_completion_bonus_toggle(
    client: TestClient, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    student, stu_token = _create_student_and_token(
        client, db_session, student_id="stu-ach-1", email="ach@svce.ac.in", reg_no="2023AC001"
    )
    admin, admin_token = _create_super_admin_and_token(client, db_session)

    # Solve Days 1..30 (Days 1..29 accepted via DB fixture + Day 30 accepted via API)
    # Default completion_bonus_enabled == False -> 50-pt completion bonus MUST NOT be awarded!
    now_rev = datetime(2026, 12, 30, 9, 0, 0, tzinfo=IST)
    for d in range(1, 30):
        db_session.add(
            Submission(
                student_id=student.id,
                challenge_id=f"dec-day-{d}",
                competition_day=d,
                leetcode_username=student.leetcode_username,
                submission_url=f"https://leetcode.com/submissions/detail/4000{d:02d}/",
                leetcode_submission_id=f"4000{d:02d}",
                status="accepted",
                submitted_at=datetime(2026, 12, d, 9, 0, 0, tzinfo=IST),
                reviewed_at=datetime(2026, 12, d, 11, 0, 0, tzinfo=IST),
                reviewed_by_admin_id=admin.id,
                within_window=True,
                attempt_number=1,
            )
        )
    db_session.commit()

    # Accept Day 30 (Hard, submitted 09:00 IST -> 30 diff + 15 time)
    _submit_and_accept_day(
        client,
        student_token=stu_token,
        admin_token=admin_token,
        day=30,
        submitted_at_ist=now_rev,
        lc_sub_id="400030",
    )

    with freeze_clock(now_rev + timedelta(minutes=30)):
        # Record daily login for Day 30 (+2 pts)
        dl = client.post(
            "/api/v1/student/daily-login",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        assert dl.status_code == 200 and dl.json()["data"]["awarded_points"] == 2

        dash = client.get(
            "/api/v1/student/dashboard",
            headers={"Authorization": f"Bearer {stu_token}"},
        ).json()["data"]
        assert dash["accepted_challenges_count"] == 30
        assert dash["current_streak"] == 30
        assert dash["longest_streak"] == 30
        assert dash["difficulty_points"] == 30
        assert dash["time_bonus_points"] == 0
        assert dash["daily_login_points"] == 2
        assert dash["streak_bonus_points"] == 150
        assert dash["completion_bonus_points"] == 0
        assert dash["total_points"] == 30 + 0 + 2 + 150
        badge_ids = {b["badge_id"] for b in dash["earned_achievements"]}
        assert badge_ids == {
            "first-blood",
            "getting-started",
            "consistency-rookie",
            "consistency-pro",
            "unstoppable",
            "perfect-month",
            "hard-mode",
            "challenge-master",
        }
        assert dash["next_streak_milestone_days"] is None

    # Client cannot self-award achievements via API
    assert (
        client.post(
            "/api/v1/student/achievements",
            headers={"Authorization": f"Bearer {stu_token}"},
            json={"badge_id": "first-blood"},
        ).status_code
        == 404
    )

    # Now enable completion_bonus_enabled in v2 via Super Admin and re-evaluate Day 30 -> +50 once!
    active_cfg = client.get(
        "/api/v1/admin/scoring-config",
        headers={"Authorization": f"Bearer {admin_token}"},
    ).json()["data"]
    v2_res = client.post(
        "/api/v1/admin/scoring-config",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "easy_points": active_cfg["easy_points"],
            "medium_points": active_cfg["medium_points"],
            "hard_points": active_cfg["hard_points"],
            "login_points": active_cfg["login_points"],
            "completion_bonus": 50,
            "completion_bonus_enabled": True,
            "streak_milestones": active_cfg["streak_milestones"],
            "time_bonus_intervals": active_cfg["time_bonus_intervals"],
        },
    )
    assert v2_res.status_code == 201
    v2_num = v2_res.json()["data"]["version"]
    assert (
        client.post(
            f"/api/v1/admin/scoring-config/{v2_num}/activate",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    comp_settings = db_session.scalar(select(CompetitionSettings).limit(1))
    day30_sub = db_session.scalar(
        select(Submission).where(Submission.student_id == student.id, Submission.competition_day == 30)
    )
    assert comp_settings is not None and day30_sub is not None
    ctx = compute_competition_context(comp_settings, now_rev + timedelta(hours=1))
    res_bonus = score_accepted_submission(
        db_session,
        submission=day30_sub,
        comp_settings=comp_settings,
        ctx=ctx,
        awarded_at_utc=now_rev + timedelta(hours=1),
    )
    db_session.commit()
    assert res_bonus["completion_bonus_points"] == 50
    assert get_student_point_breakdown(db_session, student_id=student.id).completion_bonus_points == 50


def test_ledger_immutability_idempotency_rollback_and_config_preservation(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    seed_core_reference_data(db_session)
    student, stu_token = _create_student_and_token(
        client, db_session, student_id="stu-led-1", email="led@svce.ac.in", reg_no="2023LD001"
    )
    _, admin_token = _create_super_admin_and_token(client, db_session)

    # 1. Duplicate idempotency_key produces single PointTransaction
    tx1, created1 = create_point_transaction_idempotent(
        db_session,
        student_id=student.id,
        transaction_type="challenge_difficulty",
        points=20,
        description="First tx",
        idempotency_key="idem:test:unique:1",
        scoring_config_version=1,
    )
    tx2, created2 = create_point_transaction_idempotent(
        db_session,
        student_id=student.id,
        transaction_type="challenge_difficulty",
        points=999,
        description="Duplicate attempt",
        idempotency_key="idem:test:unique:1",
        scoring_config_version=1,
    )
    db_session.commit()
    assert created1 is True and created2 is False
    assert tx1.id == tx2.id and tx2.points == 20

    # 2. If scoring fails during acceptance, submission MUST roll back to 'pending' (no partial state)
    with freeze_clock(datetime(2026, 12, 2, 9, 0, 0, tzinfo=IST)):
        sub = client.post(
            "/api/v1/student/submissions",
            headers={"Authorization": f"Bearer {stu_token}"},
            json={
                "challenge_id": "dec-day-2",
                "submission_url": "https://leetcode.com/submissions/detail/500001/",
            },
        ).json()["data"]

    def _boom(_db):
        raise RuntimeError("Simulated scoring failure")

    monkeypatch.setattr("app.services.scoring_service.load_active_scoring_config", _boom)
    with freeze_clock(datetime(2026, 12, 2, 10, 0, 0, tzinfo=IST)):
        try:
            client.post(
                f"/api/v1/admin/submissions/{sub['id']}/accept",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
        except RuntimeError:
            pass
    monkeypatch.undo()
    db_session.expire_all()
    rolled_back_sub = db_session.get(Submission, sub["id"])
    assert rolled_back_sub is not None and rolled_back_sub.status == "pending"

    # Now accept cleanly with v1 -> creates Day 2 awards under v1
    acc_v1 = _submit_and_accept_with_existing(client, admin_token, sub["id"], datetime(2026, 12, 2, 10, 0, 0, tzinfo=IST))
    assert acc_v1["scoring_config_version"] == 1
    v1_diff_tx = db_session.scalar(
        select(PointTransaction).where(
            PointTransaction.idempotency_key == f"submission:{sub['id']}:difficulty"
        )
    )
    assert v1_diff_tx is not None and v1_diff_tx.points == 20

    # 3. Validate invalid/missing/overlapping coding active-time tiers are rejected; valid v2 activation preserves v1 transactions!
    active_cfg = client.get(
        "/api/v1/admin/scoring-config",
        headers={"Authorization": f"Bearer {admin_token}"},
    ).json()["data"]
    full_tiers = active_cfg["coding_time_bonus_tiers"]

    # Gapped tier rejected (does not start at 0)
    missing_res = client.post(
        "/api/v1/admin/scoring-config",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "easy_points": 15,
            "medium_points": 30,
            "hard_points": 45,
            "login_points": 5,
            "completion_bonus": 0,
            "completion_bonus_enabled": False,
            "streak_milestones": active_cfg["streak_milestones"],
            "coding_time_bonus_enabled": True,
            "coding_time_bonus_tiers": full_tiers[1:],
        },
    )
    assert missing_res.status_code == 422

    # Overlapping tiers rejected
    overlapping = list(full_tiers)
    overlapping[1] = {**overlapping[1], "min_seconds": 800}
    overlap_res = client.post(
        "/api/v1/admin/scoring-config",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "easy_points": 15,
            "medium_points": 30,
            "hard_points": 45,
            "login_points": 5,
            "completion_bonus": 0,
            "completion_bonus_enabled": False,
            "streak_milestones": active_cfg["streak_milestones"],
            "coding_time_bonus_enabled": True,
            "coding_time_bonus_tiers": overlapping,
        },
    )
    assert overlap_res.status_code == 422

    # Create & activate v2 (Medium = 35 instead of 20)
    v2 = client.post(
        "/api/v1/admin/scoring-config",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "easy_points": 15,
            "medium_points": 35,
            "hard_points": 50,
            "login_points": 5,
            "completion_bonus": 0,
            "completion_bonus_enabled": False,
            "streak_milestones": active_cfg["streak_milestones"],
            "coding_time_bonus_enabled": True,
            "coding_time_bonus_tiers": full_tiers,
        },
    ).json()["data"]
    assert (
        client.post(
            f"/api/v1/admin/scoring-config/{v2['version']}/activate",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    # Prior v1 transaction stays untouched at 20 pts, only 1 active config exists, new Day 4 Medium awards 35!
    db_session.refresh(v1_diff_tx)
    assert v1_diff_tx.points == 20 and v1_diff_tx.scoring_config_version == 1
    assert (
        db_session.scalar(
            select(func.count(ScoringConfig.id)).where(ScoringConfig.is_active.is_(True))
        )
        == 1
    )
    acc_v2 = _submit_and_accept_day(
        client,
        student_token=stu_token,
        admin_token=admin_token,
        day=4,
        submitted_at_ist=datetime(2026, 12, 4, 10, 0, 0, tzinfo=IST),
        lc_sub_id="500002",
    )
    assert acc_v2["awarded_difficulty_points"] == 35
    assert acc_v2["scoring_config_version"] == v2["version"]


def _submit_and_accept_with_existing(client: TestClient, admin_token: str, sub_id: str, rev_dt: datetime) -> dict:
    with freeze_clock(rev_dt):
        res = client.post(
            f"/api/v1/admin/submissions/{sub_id}/accept",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert res.status_code == 200
        return res.json()["data"]


def test_concurrent_streak_milestone_award_creates_single_reward(
    migrated_engine, db_session: Session
) -> None:
    seed_core_reference_data(db_session)
    stu = Student(
        id="stu-ms-race",
        name="Milestone Race",
        reg_no="2023MR001",
        email="mr@svce.ac.in",
        college="SVCE",
        department="CSE",
        year="III Year",
        leetcode_username="mr_lc",
        password_hash=hash_password("ValidPass123!"),
        account_status="active",
        is_demo=False,
    )
    db_session.add(stu)
    db_session.commit()

    SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=migrated_engine,
        expire_on_commit=False,
    )
    award_ts = datetime(2026, 12, 3, 12, 0, 0, tzinfo=IST).astimezone(timezone.utc)

    def _worker(_idx: int) -> int:
        sess = SessionLocal()
        try:
            comp = sess.scalar(select(CompetitionSettings).limit(1))
            cfg = sess.scalar(select(ScoringConfig).where(ScoringConfig.is_active.is_(True)))
            awards = evaluate_and_award_streak_milestones(
                sess,
                student_id="stu-ms-race",
                comp_settings=comp,
                scoring_config=cfg,
                longest_streak=3,
                awarded_at_utc=award_ts,
            )
            sess.commit()
            return len(awards)
        finally:
            sess.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        counts = list(pool.map(_worker, range(4)))

    assert sum(counts) == 1
    assert (
        db_session.scalar(
            select(func.count(StreakMilestoneAward.id)).where(
                StreakMilestoneAward.student_id == "stu-ms-race"
            )
        )
        == 1
    )
    assert (
        db_session.scalar(
            select(func.count(PointTransaction.id)).where(
                PointTransaction.student_id == "stu-ms-race",
                PointTransaction.transaction_type == "streak_bonus",
            )
        )
        == 1
    )
