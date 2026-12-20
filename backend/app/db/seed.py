"""Idempotent seed helpers for core competition setup and guarded development fixtures."""

from datetime import datetime, timedelta
import secrets

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.db.seed_data import (
    ACHIEVEMENT_DEFINITIONS_SEED,
    CHALLENGES_SEED,
    DEFAULT_COMPETITION_DATA,
    DEFAULT_SCORING_DATA,
    DEMO_ACTIVITIES,
    DEMO_ANNOUNCEMENTS,
    DEMO_NOTIFICATIONS,
    DEMO_PEER_PROFILES,
    DEMO_PEER_SUBMISSIONS,
    DEMO_STUDENT_LOGINS,
    DEMO_STUDENT_PROFILE,
    DEMO_STUDENT_SUBMISSIONS,
)
from app.models import (
    AchievementDefinition,
    Admin,
    Announcement,
    AuditLog,
    AuthSession,
    Challenge,
    CompetitionSettings,
    DailyLogin,
    LeaderboardSnapshot,
    Notification,
    PointAdjustment,
    PointTransaction,
    ScoringConfig,
    StreakMilestoneAward,
    Student,
    StudentAchievement,
    StudentActivity,
    Submission,
)


def _parse_iso(iso_str: str) -> datetime:
    return datetime.fromisoformat(iso_str)


def seed_core_reference_data(
    db: Session,
    *,
    include_challenges: bool = True,
) -> dict[str, int]:
    """
    Idempotently seed non-fake reference setup required in any environment:
    competition settings, default active scoring config v1, achievement definitions,
    and (only when requested for test fixtures) initial challenge definitions.
    """
    counts = {
        "competition_settings": 0,
        "scoring_configs": 0,
        "challenges": 0,
        "achievement_definitions": 0,
    }

    settings_row = db.scalar(select(CompetitionSettings).limit(1))
    if settings_row is None:
        settings_row = CompetitionSettings(**DEFAULT_COMPETITION_DATA)
        db.add(settings_row)
        db.flush()
        counts["competition_settings"] += 1

    scoring_row = db.scalar(select(ScoringConfig).where(ScoringConfig.version == 1))
    if scoring_row is None:
        scoring_row = ScoringConfig(**DEFAULT_SCORING_DATA)
        db.add(scoring_row)
        db.flush()
        counts["scoring_configs"] += 1

    existing_days = set(db.scalars(select(Challenge.day_number)).all())
    if include_challenges:
        for (
            day,
            title,
            lc_num,
            slug,
            difficulty,
            topic,
            est_time,
            summary,
            hint,
        ) in CHALLENGES_SEED:
            if day in existing_days:
                continue
            challenge_date = settings_row.start_date + timedelta(days=day - 1)
            db.add(
                Challenge(
                    id=f"dec-day-{day}",
                    day_number=day,
                    challenge_date=challenge_date,
                    title=title,
                    leetcode_number=lc_num,
                    slug=slug,
                    leetcode_url=f"https://leetcode.com/problems/{slug}/",
                    difficulty=difficulty,
                    topic=topic,
                    estimated_time=est_time,
                    summary=summary,
                    hint=hint,
                    schedule_status="scheduled",
                    internal_notes="",
                )
            )
            counts["challenges"] += 1

    existing_badges = {
        row.id: row for row in db.scalars(select(AchievementDefinition)).all()
    }
    for badge in ACHIEVEMENT_DEFINITIONS_SEED:
        existing_row = existing_badges.get(badge["id"])
        if existing_row is None:
            db.add(AchievementDefinition(**badge))
            counts["achievement_definitions"] += 1
        else:
            for field, val in badge.items():
                if field != "id":
                    setattr(existing_row, field, val)

    db.flush()
    return counts


def seed_development_data(
    db: Session,
    *,
    settings: Settings | None = None,
    demo_student_password: str | None = None,
    include_demo_activity: bool = True,
) -> dict[str, int]:
    """
    Idempotently seed development-only demo student/peer fixtures and marked demo history.
    Strictly blocked in production environments.
    """
    active_settings = settings or get_settings()
    if active_settings.is_production:
        raise RuntimeError(
            "Development seeding is strictly forbidden when ENVIRONMENT=production."
        )

    counts = seed_core_reference_data(db)
    counts.update(
        {
            "students": 0,
            "announcements": 0,
            "submissions": 0,
            "daily_logins": 0,
            "streak_milestone_awards": 0,
            "point_transactions": 0,
            "student_achievements": 0,
            "notifications": 0,
            "student_activities": 0,
        }
    )

    challenges_by_day = {
        ch.day_number: ch for ch in db.scalars(select(Challenge)).all()
    }
    scoring_v1 = db.scalar(select(ScoringConfig).where(ScoringConfig.version == 1))

    # Announcements (marked is_demo=True)
    existing_ann_ids = set(db.scalars(select(Announcement.id)).all())
    for ann in DEMO_ANNOUNCEMENTS:
        if ann["id"] in existing_ann_ids:
            continue
        db.add(
            Announcement(
                id=ann["id"],
                title=ann["title"],
                message=ann["message"],
                type=ann["type"],
                status=ann["status"],
                scheduled_for=(
                    _parse_iso(ann["scheduled_for"]) if ann.get("scheduled_for") else None
                ),
                published_at=(
                    _parse_iso(ann["published_at"]) if ann.get("published_at") else None
                ),
                is_demo=True,
            )
        )
        counts["announcements"] += 1

    # Demo student (Raviram Anbumani)
    raw_password = demo_student_password or secrets.token_urlsafe(18)
    demo_student = db.get(Student, DEMO_STUDENT_PROFILE["id"])
    if demo_student is None:
        demo_student = Student(
            **DEMO_STUDENT_PROFILE,
            password_hash=hash_password(raw_password),
            account_status="active",
            is_demo=True,
        )
        db.add(demo_student)
        counts["students"] += 1

    # Demo peers
    for pid, name, reg_no, dept, year, lc_user, avatar_color in DEMO_PEER_PROFILES:
        if db.get(Student, pid) is None:
            db.add(
                Student(
                    id=pid,
                    name=name,
                    reg_no=reg_no,
                    email=f"{reg_no.lower()}@svce.ac.in",
                    college="SVCE",
                    department=dept,
                    year=year,
                    leetcode_username=lc_user,
                    password_hash=hash_password(secrets.token_urlsafe(18)),
                    avatar_color=avatar_color,
                    account_status="active",
                    is_demo=True,
                )
            )
            counts["students"] += 1

    db.flush()

    if not include_demo_activity:
        db.commit()
        return counts

    # Demo historical logins for stu-raviram (Days 1..11)
    login_pts = scoring_v1.login_points if scoring_v1 else 2
    for day, ts_iso in DEMO_STUDENT_LOGINS.items():
        exists_login = db.scalar(
            select(DailyLogin).where(
                DailyLogin.student_id == DEMO_STUDENT_PROFILE["id"],
                DailyLogin.competition_day == day,
            )
        )
        if exists_login is None:
            login_ts = _parse_iso(ts_iso)
            login_id = f"demo-login-raviram-day-{day}"
            db.add(
                DailyLogin(
                    id=login_id,
                    student_id=DEMO_STUDENT_PROFILE["id"],
                    competition_day=day,
                    logged_in_at=login_ts,
                    awarded_points=login_pts,
                    scoring_config_version=1,
                    is_demo=True,
                )
            )
            counts["daily_logins"] += 1

            idem = f"demo:daily_login:{DEMO_STUDENT_PROFILE['id']}:day:{day}"
            if not db.scalar(
                select(PointTransaction).where(PointTransaction.idempotency_key == idem)
            ):
                db.add(
                    PointTransaction(
                        student_id=DEMO_STUDENT_PROFILE["id"],
                        related_event_id=login_id,
                        transaction_type="daily_login",
                        points=login_pts,
                        description=f"Daily login participation bonus for Day {day}",
                        scoring_config_version=1,
                        idempotency_key=idem,
                        is_demo=True,
                        created_at=login_ts,
                    )
                )
                counts["point_transactions"] += 1

    # Demo historical accepted submissions + ledger transactions for stu-raviram
    for (
        day,
        sub_url,
        lc_sub_id,
        submitted_iso,
        reviewed_iso,
        note,
        diff_pts,
        time_bonus,
    ) in DEMO_STUDENT_SUBMISSIONS:
        sub_id = f"demo-sub-raviram-day-{day}"
        challenge = challenges_by_day.get(day)
        if challenge is None:
            continue
        sub_row = db.get(Submission, sub_id)
        submitted_at = _parse_iso(submitted_iso)
        reviewed_at = _parse_iso(reviewed_iso)
        if sub_row is None:
            sub_row = Submission(
                id=sub_id,
                student_id=DEMO_STUDENT_PROFILE["id"],
                challenge_id=challenge.id,
                competition_day=day,
                leetcode_username=DEMO_STUDENT_PROFILE["leetcode_username"],
                submission_url=sub_url,
                leetcode_submission_id=lc_sub_id,
                status="accepted",
                submitted_at=submitted_at,
                within_window=True,
                window_override_approved=False,
                reviewed_at=reviewed_at,
                reviewer_note=note,
                attempt_number=1,
                awarded_difficulty_points=diff_pts,
                awarded_time_bonus=time_bonus,
                scoring_config_version=1,
                is_demo=True,
            )
            db.add(sub_row)
            counts["submissions"] += 1

        diff_key = f"demo:diff:{sub_id}"
        if not db.scalar(
            select(PointTransaction).where(PointTransaction.idempotency_key == diff_key)
        ):
            db.add(
                PointTransaction(
                    student_id=DEMO_STUDENT_PROFILE["id"],
                    related_submission_id=sub_id,
                    transaction_type="challenge_difficulty",
                    points=diff_pts,
                    description=f"Day {day} accepted ({challenge.difficulty})",
                    scoring_config_version=1,
                    idempotency_key=diff_key,
                    is_demo=True,
                    created_at=reviewed_at,
                )
            )
            counts["point_transactions"] += 1

        time_key = f"demo:time:{sub_id}"
        if not db.scalar(
            select(PointTransaction).where(PointTransaction.idempotency_key == time_key)
        ):
            db.add(
                PointTransaction(
                    student_id=DEMO_STUDENT_PROFILE["id"],
                    related_submission_id=sub_id,
                    transaction_type="time_bonus",
                    points=time_bonus,
                    description=f"Day {day} solving-time bonus",
                    scoring_config_version=1,
                    idempotency_key=time_key,
                    is_demo=True,
                    created_at=reviewed_at,
                )
            )
            counts["point_transactions"] += 1

    # Demo streak milestone awards reached during Days 4..11 (3d on Day 6, 7d on Day 10)
    for milestone_days, bonus, ts_iso in [
        (3, 5, "2026-12-06T12:30:00+05:30"),
        (7, 15, "2026-12-10T12:35:00+05:30"),
    ]:
        awarded_at = _parse_iso(ts_iso)
        award_row = db.scalar(
            select(StreakMilestoneAward).where(
                StreakMilestoneAward.student_id == DEMO_STUDENT_PROFILE["id"],
                StreakMilestoneAward.milestone_days == milestone_days,
            )
        )
        if award_row is None:
            award_id = f"demo-streak-raviram-{milestone_days}d"
            db.add(
                StreakMilestoneAward(
                    id=award_id,
                    student_id=DEMO_STUDENT_PROFILE["id"],
                    milestone_days=milestone_days,
                    awarded_points=bonus,
                    scoring_config_version=1,
                    awarded_at=awarded_at,
                    is_demo=True,
                )
            )
            counts["streak_milestone_awards"] += 1

            idem = f"demo:streak:{DEMO_STUDENT_PROFILE['id']}:{milestone_days}"
            if not db.scalar(
                select(PointTransaction).where(PointTransaction.idempotency_key == idem)
            ):
                db.add(
                    PointTransaction(
                        student_id=DEMO_STUDENT_PROFILE["id"],
                        related_event_id=award_id,
                        transaction_type="streak_bonus",
                        points=bonus,
                        description=f"{milestone_days}-day solving streak milestone bonus",
                        scoring_config_version=1,
                        idempotency_key=idem,
                        is_demo=True,
                        created_at=awarded_at,
                    )
                )
                counts["point_transactions"] += 1

    # Demo peer submissions for submission verification testing
    for idx, (
        stu_id,
        day,
        lc_user,
        sub_url,
        lc_sub_id,
        status,
        sub_iso,
        rev_iso,
        note,
        diff_pts,
        time_bonus,
    ) in enumerate(DEMO_PEER_SUBMISSIONS, start=1):
        sub_id = f"demo-psub-{idx}"
        challenge = challenges_by_day.get(day)
        if challenge is None:
            continue
        if db.get(Submission, sub_id) is None:
            sub_ts = _parse_iso(sub_iso)
            rev_ts = _parse_iso(rev_iso) if rev_iso else None
            db.add(
                Submission(
                    id=sub_id,
                    student_id=stu_id,
                    challenge_id=challenge.id,
                    competition_day=day,
                    leetcode_username=lc_user,
                    submission_url=sub_url,
                    leetcode_submission_id=lc_sub_id,
                    status=status,
                    submitted_at=sub_ts,
                    within_window=True,
                    window_override_approved=False,
                    reviewed_at=rev_ts,
                    reviewer_note=note,
                    attempt_number=1,
                    awarded_difficulty_points=diff_pts,
                    awarded_time_bonus=time_bonus,
                    scoring_config_version=1,
                    is_demo=True,
                )
            )
            counts["submissions"] += 1

            if status == "accepted":
                diff_key = f"demo:diff:{sub_id}"
                if not db.scalar(
                    select(PointTransaction).where(PointTransaction.idempotency_key == diff_key)
                ):
                    db.add(
                        PointTransaction(
                            student_id=stu_id,
                            related_submission_id=sub_id,
                            transaction_type="challenge_difficulty",
                            points=diff_pts,
                            description=f"Day {day} accepted ({challenge.difficulty})",
                            scoring_config_version=1,
                            idempotency_key=diff_key,
                            is_demo=True,
                            created_at=rev_ts or sub_ts,
                        )
                    )
                    counts["point_transactions"] += 1

                time_key = f"demo:time:{sub_id}"
                if not db.scalar(
                    select(PointTransaction).where(PointTransaction.idempotency_key == time_key)
                ):
                    db.add(
                        PointTransaction(
                            student_id=stu_id,
                            related_submission_id=sub_id,
                            transaction_type="time_bonus",
                            points=time_bonus,
                            description=f"Day {day} solving-time bonus",
                            scoring_config_version=1,
                            idempotency_key=time_key,
                            is_demo=True,
                            created_at=rev_ts or sub_ts,
                        )
                    )
                    counts["point_transactions"] += 1

    # Demo unlocked badges for stu-raviram
    for badge_id, ts_iso in [
        ("first-blood", "2026-12-01T13:10:00+05:30"),
        ("getting-started", "2026-12-04T12:45:00+05:30"),
        ("hard-mode", "2026-12-05T13:50:00+05:30"),
        ("consistency-rookie", "2026-12-06T12:30:00+05:30"),
        ("consistency-pro", "2026-12-10T12:35:00+05:30"),
    ]:
        exists_ach = db.scalar(
            select(StudentAchievement).where(
                StudentAchievement.student_id == DEMO_STUDENT_PROFILE["id"],
                StudentAchievement.badge_id == badge_id,
            )
        )
        if exists_ach is None:
            db.add(
                StudentAchievement(
                    student_id=DEMO_STUDENT_PROFILE["id"],
                    badge_id=badge_id,
                    unlocked_at=_parse_iso(ts_iso),
                    seen=True,
                    is_demo=True,
                )
            )
            counts["student_achievements"] += 1

    # Demo notifications for stu-raviram
    for nid, ntype, title, message, link, is_read, ts_iso in DEMO_NOTIFICATIONS:
        if db.get(Notification, nid) is None:
            db.add(
                Notification(
                    id=nid,
                    student_id=DEMO_STUDENT_PROFILE["id"],
                    type=ntype,
                    title=title,
                    message=message,
                    link=link,
                    is_read=is_read,
                    is_demo=True,
                    created_at=_parse_iso(ts_iso),
                )
            )
            counts["notifications"] += 1

    # Demo activities for stu-raviram
    for aid, atype, title, detail, points, ts_iso in DEMO_ACTIVITIES:
        if db.get(StudentActivity, aid) is None:
            db.add(
                StudentActivity(
                    id=aid,
                    student_id=DEMO_STUDENT_PROFILE["id"],
                    type=atype,
                    title=title,
                    detail=detail,
                    points=points,
                    is_demo=True,
                    created_at=_parse_iso(ts_iso),
                )
            )
            counts["student_activities"] += 1

    db.commit()
    return counts


def reset_development_data(
    db: Session,
    *,
    settings: Settings | None = None,
    confirm_reset: bool = False,
) -> None:
    """
    Safely wipe all development tables (preserving admin accounts if desired? Wipes all tables
    respecting FK order) ONLY in non-production environments with explicit confirmation.
    """
    active_settings = settings or get_settings()
    if active_settings.is_production:
        raise RuntimeError(
            "Resetting database data is strictly forbidden when ENVIRONMENT=production."
        )
    if not confirm_reset:
        raise RuntimeError("confirm_reset=True is required to execute development DB reset.")

    for model in (
        AuthSession,
        AuditLog,
        LeaderboardSnapshot,
        StudentActivity,
        Notification,
        StudentAchievement,
        PointAdjustment,
        PointTransaction,
        StreakMilestoneAward,
        DailyLogin,
        Submission,
        Announcement,
        Challenge,
        ScoringConfig,
        CompetitionSettings,
        AchievementDefinition,
        Student,
        Admin,
    ):
        db.execute(delete(model))
    db.commit()
