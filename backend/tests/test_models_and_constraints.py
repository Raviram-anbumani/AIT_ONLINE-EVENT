from datetime import date, datetime, timezone
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable

import app.models as models_pkg
from app.core.security import hash_password, verify_password
from app.db.base import Base
from app.db.seed import seed_core_reference_data
from app.db.validators import (
    validate_coding_time_bonus_tiers_config,
    validate_streak_milestones_config,
    validate_time_bonus_intervals_config,
)
from app.models import (
    AchievementDefinition,
    Admin,
    Challenge,
    CompetitionSettings,
    DailyLogin,
    PointAdjustment,
    PointTransaction,
    ScoringConfig,
    StreakMilestoneAward,
    Student,
    StudentAchievement,
    Submission,
)


EXPECTED_TABLES = {
    "students",
    "admins",
    "competition_settings",
    "challenges",
    "scoring_configs",
    "submissions",
    "daily_logins",
    "streak_milestone_awards",
    "point_transactions",
    "point_adjustments",
    "achievement_definitions",
    "student_achievements",
    "announcements",
    "notifications",
    "student_activities",
    "leaderboard_snapshots",
    "audit_logs",
    "auth_sessions",
    "coding_sessions",
    "coding_session_events",
    "excel_import_batches",
}


def test_all_models_import_and_register_metadata() -> None:
    assert len(models_pkg.__all__) == 21
    registered_tables = set(Base.metadata.tables.keys())
    assert EXPECTED_TABLES.issubset(registered_tables)
    assert len(registered_tables) == len(EXPECTED_TABLES)


def test_alembic_migration_matches_metadata_with_zero_drift(migrated_engine) -> None:
    inspector = inspect(migrated_engine)
    db_tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(db_tables)
    assert "alembic_version" in db_tables

    with migrated_engine.connect() as conn:
        mc = MigrationContext.configure(conn)
        diff = compare_metadata(mc, Base.metadata)
        assert diff == [], f"Unexpected Alembic metadata diff: {diff}"


def test_mysql_ddl_compiles_with_utf8mb4() -> None:
    dialect = mysql.dialect()
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert "utf8mb4" in ddl
        assert "utf8mb4_unicode_ci" in ddl
        assert "InnoDB" in ddl


def test_unique_student_email_and_reg_no(db_session) -> None:
    s1 = Student(
        name="Alice One",
        reg_no="23BIT001",
        email="alice@svce.ac.in",
        college="SVCE",
        department="Information Technology",
        year="Third Year",
        leetcode_username="alice_lc",
        password_hash=hash_password("StrongPass123!"),
    )
    db_session.add(s1)
    db_session.commit()

    # Duplicate email blocked
    db_session.add(
        Student(
            name="Alice Two",
            reg_no="23BIT002",
            email="alice@svce.ac.in",
            college="SVCE",
            department="Information Technology",
            year="Third Year",
            leetcode_username="alice2_lc",
            password_hash=hash_password("StrongPass123!"),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Duplicate reg_no blocked
    db_session.add(
        Student(
            name="Bob One",
            reg_no="23BIT001",
            email="bob@svce.ac.in",
            college="SVCE",
            department="Computer Science",
            year="Third Year",
            leetcode_username="bob_lc",
            password_hash=hash_password("StrongPass123!"),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_unique_admin_email(db_session) -> None:
    a1 = Admin(
        name="Admin One",
        email="admin@decanddash.in",
        password_hash=hash_password("AdminPass123!"),
        role="super_admin",
        title="Lead",
        department="IT",
    )
    db_session.add(a1)
    db_session.commit()

    db_session.add(
        Admin(
            name="Admin Duplicate",
            email="admin@decanddash.in",
            password_hash=hash_password("AdminPass456!"),
            role="admin",
            title="Reviewer",
            department="CSE",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_one_challenge_per_competition_day(db_session) -> None:
    db_session.add(
        Challenge(
            day_number=1,
            challenge_date=date(2026, 12, 1),
            title="Group Anagrams",
            leetcode_number=49,
            slug="group-anagrams",
            leetcode_url="https://leetcode.com/problems/group-anagrams/",
            difficulty="Medium",
            topic="Arrays",
            estimated_time="20 min",
            summary="Summary",
            hint="Hint",
            schedule_status="scheduled",
            internal_notes="",
        )
    )
    db_session.commit()

    db_session.add(
        Challenge(
            day_number=1,
            challenge_date=date(2026, 12, 2),
            title="Duplicate Day",
            leetcode_number=238,
            slug="product-of-array-except-self",
            leetcode_url="https://leetcode.com/problems/product-of-array-except-self/",
            difficulty="Medium",
            topic="Prefix",
            estimated_time="20 min",
            summary="Summary",
            hint="Hint",
            schedule_status="scheduled",
            internal_notes="",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_unique_daily_login_streak_milestone_and_achievement(db_session) -> None:
    seed_core_reference_data(db_session)
    student = Student(
        id="stu-constraint-test",
        name="Constraint Tester",
        reg_no="23BIT999",
        email="tester@svce.ac.in",
        college="SVCE",
        department="IT",
        year="Third Year",
        leetcode_username="tester_lc",
        password_hash=hash_password("Pass123456!"),
    )
    db_session.add(student)
    db_session.commit()

    now_utc = datetime.now(timezone.utc)

    # Daily login uniqueness
    db_session.add(
        DailyLogin(
            student_id=student.id,
            competition_day=1,
            logged_in_at=now_utc,
            awarded_points=2,
            scoring_config_version=1,
        )
    )
    db_session.commit()
    db_session.add(
        DailyLogin(
            student_id=student.id,
            competition_day=1,
            logged_in_at=now_utc,
            awarded_points=2,
            scoring_config_version=1,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Streak milestone uniqueness
    db_session.add(
        StreakMilestoneAward(
            student_id=student.id,
            milestone_days=3,
            awarded_points=5,
            scoring_config_version=1,
            awarded_at=now_utc,
        )
    )
    db_session.commit()
    db_session.add(
        StreakMilestoneAward(
            student_id=student.id,
            milestone_days=3,
            awarded_points=5,
            scoring_config_version=1,
            awarded_at=now_utc,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Achievement uniqueness
    db_session.add(
        StudentAchievement(
            student_id=student.id,
            badge_id="first-blood",
            unlocked_at=now_utc,
            seen=False,
        )
    )
    db_session.commit()
    db_session.add(
        StudentAchievement(
            student_id=student.id,
            badge_id="first-blood",
            unlocked_at=now_utc,
            seen=False,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_submission_retains_rejected_attempts_and_blocks_duplicate_accepted(db_session) -> None:
    seed_core_reference_data(db_session)
    s = Student(
        id="stu-sub-history",
        name="Sub Tester",
        reg_no="23BIT888",
        email="sub@svce.ac.in",
        college="SVCE",
        department="IT",
        year="Third Year",
        leetcode_username="sub_lc",
        password_hash=hash_password("Pass123456!"),
    )
    db_session.add(s)
    db_session.commit()

    ch = db_session.query(Challenge).filter_by(day_number=1).one()
    now_utc = datetime.now(timezone.utc)

    # Attempt 1 & 2 rejected are both retained cleanly
    db_session.add(
        Submission(
            student_id=s.id,
            challenge_id=ch.id,
            competition_day=1,
            leetcode_username="sub_lc",
            submission_url="https://leetcode.com/problems/group-anagrams/submissions/1001/",
            leetcode_submission_id="1001",
            status="rejected",
            submitted_at=now_utc,
            within_window=True,
            attempt_number=1,
        )
    )
    db_session.add(
        Submission(
            student_id=s.id,
            challenge_id=ch.id,
            competition_day=1,
            leetcode_username="sub_lc",
            submission_url="https://leetcode.com/problems/group-anagrams/submissions/1002/",
            leetcode_submission_id="1002",
            status="rejected",
            submitted_at=now_utc,
            within_window=True,
            attempt_number=2,
        )
    )
    db_session.commit()

    # Attempt 3 accepted succeeds
    db_session.add(
        Submission(
            student_id=s.id,
            challenge_id=ch.id,
            competition_day=1,
            leetcode_username="sub_lc",
            submission_url="https://leetcode.com/problems/group-anagrams/submissions/1003/",
            leetcode_submission_id="1003",
            status="accepted",
            submitted_at=now_utc,
            within_window=True,
            attempt_number=3,
            awarded_difficulty_points=20,
            awarded_time_bonus=15,
            scoring_config_version=1,
        )
    )
    db_session.commit()

    # Attempt 4 accepted on SAME day is blocked at DB constraint level
    db_session.add(
        Submission(
            student_id=s.id,
            challenge_id=ch.id,
            competition_day=1,
            leetcode_username="sub_lc",
            submission_url="https://leetcode.com/problems/group-anagrams/submissions/1004/",
            leetcode_submission_id="1004",
            status="accepted",
            submitted_at=now_utc,
            within_window=True,
            attempt_number=4,
            awarded_difficulty_points=20,
            awarded_time_bonus=15,
            scoring_config_version=1,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_foreign_key_relationships_and_point_ledger_linkage(db_session) -> None:
    seed_core_reference_data(db_session)
    admin = Admin(
        id="adm-fk-1",
        name="Organizer",
        email="org@decanddash.in",
        password_hash=hash_password("SuperSecret123!"),
        role="super_admin",
        title="Lead",
        department="IT",
    )
    student = Student(
        id="stu-fk-1",
        name="FK Student",
        reg_no="23BIT777",
        email="fk@svce.ac.in",
        college="SVCE",
        department="IT",
        year="Third Year",
        leetcode_username="fk_lc",
        password_hash=hash_password("StudentPass123!"),
    )
    db_session.add_all([admin, student])
    db_session.flush()

    tx = PointTransaction(
        id="tx-fk-1",
        student_id=student.id,
        transaction_type="manual_adjustment",
        points=5,
        description="Verified manual correction",
        related_admin_id=admin.id,
        idempotency_key="adj:test:1",
    )
    db_session.add(tx)
    db_session.flush()

    adj = PointAdjustment(
        student_id=student.id,
        admin_id=admin.id,
        point_transaction_id=tx.id,
        amount=5,
        previous_points=0,
        new_points=5,
        reason="Test adjustment",
    )
    db_session.add(adj)
    db_session.commit()

    db_session.refresh(student)
    assert len(student.point_transactions) == 1
    assert student.point_adjustments[0].point_transaction.id == tx.id
    assert student.point_adjustments[0].admin.email == "org@decanddash.in"


def test_scoring_defaults_and_all_24_time_bonus_intervals(db_session) -> None:
    seed_core_reference_data(db_session)
    cfg = db_session.query(ScoringConfig).filter_by(version=1, is_active=True).one()

    assert cfg.easy_points == 10
    assert cfg.medium_points == 20
    assert cfg.hard_points == 30
    assert cfg.login_points == 2
    assert cfg.completion_bonus == 50
    assert len(cfg.streak_milestones_json) == 4
    assert [m["days"] for m in cfg.streak_milestones_json] == [3, 7, 15, 30]
    assert [m["bonus"] for m in cfg.streak_milestones_json] == [5, 15, 30, 100]

    tiers = validate_coding_time_bonus_tiers_config(cfg.coding_time_bonus_tiers_json)
    assert cfg.coding_time_bonus_enabled is True
    assert len(tiers) == 6
    assert tiers[0]["min_seconds"] == 0 and tiers[0]["max_seconds"] == 900 and tiers[0]["bonus"] == 10
    assert tiers[-1]["min_seconds"] == 5401 and tiers[-1]["max_seconds"] is None and tiers[-1]["bonus"] == 0
    assert cfg.time_bonus_intervals_json == []

    # Gap or overlap rejection verified on coding active-time tiers
    with pytest.raises(ValueError):
        validate_coding_time_bonus_tiers_config(tiers[1:])
    with pytest.raises(ValueError):
        validate_coding_time_bonus_tiers_config([tiers[0], {**tiers[1], "min_seconds": 800}])
    with pytest.raises(ValueError):
        validate_streak_milestones_config([{"days": 3, "bonus": 5}, {"days": 3, "bonus": 10}])


def test_password_hashes_are_argon2_never_plaintext() -> None:
    raw = "TestSecret#2026"
    hashed = hash_password(raw)
    assert hashed != raw
    assert hashed.startswith("$argon2")
    assert verify_password(raw, hashed) is True
    assert verify_password("wrong-pass", hashed) is False


def test_single_active_scoring_config_and_duplicate_leetcode_sub_id(db_session) -> None:
    seed_core_reference_data(db_session)
    db_session.commit()
    cfg_v1 = db_session.query(ScoringConfig).filter_by(version=1).one()

    # Second active scoring config blocked while v1 is active
    db_session.add(
        ScoringConfig(
            version=2,
            easy_points=10,
            medium_points=20,
            hard_points=30,
            login_points=2,
            completion_bonus=50,
            streak_milestones_json=cfg_v1.streak_milestones_json,
            time_bonus_intervals_json=cfg_v1.time_bonus_intervals_json,
            is_active=True,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Deactivating v1 and flushing allows v2 to become the sole active config
    cfg_v1 = db_session.query(ScoringConfig).filter_by(version=1).one()
    cfg_v1.is_active = False
    db_session.flush()
    db_session.add(
        ScoringConfig(
            version=2,
            easy_points=15,
            medium_points=25,
            hard_points=35,
            login_points=3,
            completion_bonus=60,
            streak_milestones_json=cfg_v1.streak_milestones_json,
            time_bonus_intervals_json=cfg_v1.time_bonus_intervals_json,
            is_active=True,
        )
    )
    db_session.commit()

    # Two different students cannot claim the same leetcode_submission_id
    s1 = Student(
        id="stu-lc-1",
        name="Student One",
        reg_no="23BIT101",
        email="s1@svce.ac.in",
        college="SVCE",
        department="IT",
        year="Third Year",
        leetcode_username="lc_one",
        password_hash=hash_password("Pass123456!"),
    )
    s2 = Student(
        id="stu-lc-2",
        name="Student Two",
        reg_no="23BIT102",
        email="s2@svce.ac.in",
        college="SVCE",
        department="IT",
        year="Third Year",
        leetcode_username="lc_two",
        password_hash=hash_password("Pass123456!"),
    )
    db_session.add_all([s1, s2])
    db_session.flush()

    ch = db_session.query(Challenge).filter_by(day_number=1).one()
    now_utc = datetime.now(timezone.utc)
    db_session.add(
        Submission(
            student_id=s1.id,
            challenge_id=ch.id,
            competition_day=1,
            leetcode_username="lc_one",
            submission_url="https://leetcode.com/problems/group-anagrams/submissions/9990001/",
            leetcode_submission_id="9990001",
            status="pending",
            submitted_at=now_utc,
            within_window=True,
            attempt_number=1,
        )
    )
    db_session.commit()

    db_session.add(
        Submission(
            student_id=s2.id,
            challenge_id=ch.id,
            competition_day=1,
            leetcode_username="lc_two",
            submission_url="https://leetcode.com/problems/group-anagrams/submissions/9990001/",
            leetcode_submission_id="9990001",
            status="pending",
            submitted_at=now_utc,
            within_window=True,
            attempt_number=1,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
