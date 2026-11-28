import pytest
from sqlalchemy import func, select

from app.core.security import verify_password
from app.db.seed import reset_development_data, seed_development_data
from app.models import (
    AchievementDefinition,
    Announcement,
    Challenge,
    CompetitionSettings,
    DailyLogin,
    Notification,
    PointTransaction,
    ScoringConfig,
    StreakMilestoneAward,
    Student,
    StudentAchievement,
    StudentActivity,
    Submission,
)


def test_development_seed_is_idempotent(db_session, dev_settings) -> None:
    first = seed_development_data(
        db_session,
        settings=dev_settings,
        demo_student_password="DevStudentPassword#1",
    )
    assert first["competition_settings"] == 1
    assert first["scoring_configs"] == 1
    assert first["challenges"] == 30
    assert first["achievement_definitions"] == 8
    assert first["students"] == 9  # Raviram + 8 peers

    # Running seed a second time must insert 0 duplicates
    second = seed_development_data(
        db_session,
        settings=dev_settings,
        demo_student_password="DevStudentPassword#1",
    )
    assert all(count == 0 for count in second.values())

    assert db_session.scalar(select(func.count(Challenge.id))) == 30
    assert db_session.scalar(select(func.count(AchievementDefinition.id))) == 8
    assert db_session.scalar(select(func.count(Student.id))) == 9
    assert db_session.scalar(select(func.count(CompetitionSettings.id))) == 1
    assert db_session.scalar(select(func.count(ScoringConfig.id))) == 1
    assert db_session.scalar(select(func.count(Announcement.id))) == 3

    # Verify demo student password was hashed using Argon2 (not plaintext)
    raviram = db_session.get(Student, "stu-raviram")
    assert raviram is not None
    assert raviram.password_hash.startswith("$argon2")
    assert raviram.password_hash != "DevStudentPassword#1"
    assert verify_password("DevStudentPassword#1", raviram.password_hash)

    # Verify ledger sum matches Raviram's seeded score components:
    # 10 accepted solves (230 diff + 159 time) + 11 daily logins (22) + 2 streak milestones (20) = 431
    total_pts = db_session.scalar(
        select(func.sum(PointTransaction.points)).where(
            PointTransaction.student_id == "stu-raviram"
        )
    )
    assert total_pts == 431
    assert db_session.scalar(
        select(func.count(DailyLogin.id)).where(DailyLogin.student_id == "stu-raviram")
    ) == 11
    assert db_session.scalar(
        select(func.count(StreakMilestoneAward.id)).where(
            StreakMilestoneAward.student_id == "stu-raviram"
        )
    ) == 2
    assert db_session.scalar(
        select(func.count(StudentAchievement.id)).where(
            StudentAchievement.student_id == "stu-raviram"
        )
    ) == 5
    assert db_session.scalar(
        select(func.count(Notification.id)).where(Notification.student_id == "stu-raviram")
    ) == 5
    assert db_session.scalar(
        select(func.count(StudentActivity.id)).where(
            StudentActivity.student_id == "stu-raviram"
        )
    ) == 5
    assert db_session.scalar(select(func.count(Submission.id))) == 17


def test_production_seeding_and_reset_are_blocked(db_session, prod_settings) -> None:
    with pytest.raises(RuntimeError, match="production"):
        seed_development_data(db_session, settings=prod_settings)

    with pytest.raises(RuntimeError, match="production"):
        reset_development_data(db_session, settings=prod_settings, confirm_reset=True)
