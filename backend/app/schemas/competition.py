from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.student import StudentPublicProfile

CalendarDayState = Literal[
    "Upcoming",
    "Available",
    "Pending",
    "Accepted",
    "Rejected",
    "Missed",
    "Missing",
]
SubmissionStatusLiteral = Literal["pending", "accepted", "rejected"]


class StudentChallengePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    day_number: int
    challenge_date: date
    title: str
    difficulty: str
    topic: str
    estimated_time: str
    description: str
    hint: str
    input_format: str = ""
    output_format: str = ""
    examples: list[dict] = Field(default_factory=list)
    constraints_text: str = ""
    supported_languages: list[str] = Field(default_factory=list)
    starter_code: dict[str, str] = Field(default_factory=dict)


class StudentChallengeSubmissionBrief(BaseModel):
    id: str
    status: SubmissionStatusLiteral
    verification_status: Literal["PENDING_REVIEW", "ACCEPTED", "REJECTED"] = "PENDING_REVIEW"
    submission_mode: Literal["leetcode_url", "coding_arena"] = "coding_arena"
    programming_language: str | None = None
    attempt_number: int
    active_solving_seconds: int = 0
    exit_count_at_submit: int = 0
    submitted_at: datetime
    submitted_at_ist: datetime
    reviewed_at: datetime | None = None
    reviewed_at_ist: datetime | None = None
    rejection_reason: str | None = None


class SubmissionWindowInfo(BaseModel):
    opens_at_ist: datetime
    closes_at_ist: datetime
    closes_at_exclusive_ist: datetime
    remaining_seconds: int
    is_open: bool
    policy: str


class StudentCompetitionInfoData(BaseModel):
    competition_name: str
    tagline: str
    description: str
    start_date: date
    end_date: date
    conclusion_date: date
    winner_announcement_period: str
    total_days: int
    timezone: str
    status: Literal["upcoming", "active", "completed"]
    current_day: int
    completed_days: int
    submission_window_start: str
    submission_window_end: str
    submission_deadline_policy: str
    is_submission_window_open: bool
    server_time_ist: datetime
    is_time_simulated: bool = False
    supported_languages: list[str] = Field(default_factory=list)
    rules_version: str = "2026.1"
    max_arena_exits: int = 3
    competition_rules: list[str]


class AchievementDefinitionItem(BaseModel):
    id: str
    name: str
    description: str
    requirement: str
    icon_name: str
    accent: str
    points_hint: str
    metric: str
    target: int
    display_order: int


class EarnedAchievementItem(BaseModel):
    badge_id: str
    name: str
    description: str
    requirement: str
    icon_name: str
    accent: str
    points_hint: str
    unlocked_at: datetime
    seen: bool


class StudentAnnouncementItem(BaseModel):
    id: str
    title: str
    message: str
    type: str
    published_at: datetime | None = None


class StudentDashboardData(BaseModel):
    student: StudentPublicProfile
    competition_name: str
    competition_status: Literal["upcoming", "active", "completed"]
    start_date: date
    end_date: date
    current_day: int
    total_days: int
    completed_days: int
    accepted_challenges_count: int
    pending_submissions_count: int
    rejected_submissions_count: int
    current_streak: int = 0
    longest_streak: int = 0
    total_points: int = 0
    difficulty_points: int = 0
    time_bonus_points: int = 0
    daily_login_points: int = 0
    streak_bonus_points: int = 0
    completion_bonus_points: int = 0
    adjustment_points: int = 0
    earned_achievements: list[EarnedAchievementItem] = []
    achievement_definitions: list[AchievementDefinitionItem] = []
    next_streak_milestone_days: int | None = None
    next_streak_milestone_bonus: int | None = None
    days_to_next_streak_milestone: int | None = None
    current_rank: int | None = None
    total_participants: int = 0
    points_source: str = "persisted_ledger"
    today_challenge_available: bool
    today_challenge_id: str | None = None
    today_submission_status: Literal[
        "not_submitted", "pending", "accepted", "rejected", "unavailable"
    ]
    today_submission_eligible: bool
    has_submitted_today: bool
    today_daily_login_recorded: bool
    today_daily_login_points: int | None = None
    today_exits_used: int = 0
    today_exits_remaining: int = 5
    today_arena_status: str = "NOT_STARTED"
    today_active_coding_seconds: int = 0
    today_projected_time_bonus: int = 0


class CalendarDayChallengeSummary(BaseModel):
    id: str
    title: str
    difficulty: str
    topic: str


class CalendarDayEntry(BaseModel):
    day_number: int
    date: date
    state: CalendarDayState
    is_locked: bool
    submission_status: SubmissionStatusLiteral | None = None
    solving_credit_earned: bool
    challenge: CalendarDayChallengeSummary | None = None


class StudentCalendarData(BaseModel):
    competition_name: str
    competition_status: Literal["upcoming", "active", "completed"]
    current_day: int
    total_days: int
    days: list[CalendarDayEntry]


class TodayChallengeData(BaseModel):
    available: bool
    reason_code: Literal[
        "open",
        "competition_upcoming",
        "competition_completed",
        "challenge_not_scheduled",
    ]
    competition_status: Literal["upcoming", "active", "completed"]
    current_day: int
    challenge: StudentChallengePublic | None = None
    window: SubmissionWindowInfo | None = None
    submission_status: Literal[
        "not_submitted", "pending", "accepted", "rejected", "unavailable"
    ]
    latest_submission: StudentChallengeSubmissionBrief | None = None
    attempts_count: int = 0
    submitted_versions_count: int = 0
    exits_used: int = 0
    exits_remaining: int = 5
    max_exits: int = 3
    arena_status: str = "NOT_STARTED"
    accumulated_active_seconds: int = 0
    projected_time_bonus: int = 0
    coding_time_bonus_enabled: bool = True
    coding_time_bonus_tiers: list[dict] = Field(default_factory=list)
    can_submit: bool = False
    submission_message: str


class StudentChallengeListItem(BaseModel):
    challenge: StudentChallengePublic
    day_state: Literal["Available", "Pending", "Accepted", "Rejected", "Missed", "Missing"]
    submission_status: SubmissionStatusLiteral | None = None
    solving_credit_earned: bool


class PaginatedStudentChallengesData(BaseModel):
    items: list[StudentChallengeListItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class StudentChallengeDetailData(BaseModel):
    challenge: StudentChallengePublic
    day_state: Literal["Available", "Pending", "Accepted", "Rejected", "Missed", "Missing"]
    submission_status: SubmissionStatusLiteral | None = None
    solving_credit_earned: bool
    can_submit: bool
    attempts_count: int
    latest_submission: StudentChallengeSubmissionBrief | None = None


class DailyLoginData(BaseModel):
    student_id: str
    competition_day: int
    competition_date: date
    logged_in_at_utc: datetime
    logged_in_at_ist: datetime
    newly_recorded: bool
    already_recorded: bool
    awarded_points: int = 0


class AdminChallengeItem(BaseModel):
    id: str
    day_number: int | None = None
    challenge_date: date | None = None
    pool_order: int | None = None
    import_batch_id: str | None = None
    archived_at: datetime | None = None
    title: str
    leetcode_number: int = 0
    slug: str
    leetcode_url: str
    difficulty: str
    topic: str
    estimated_time: str
    description: str
    hint: str
    schedule_status: str
    internal_notes: str
    input_format: str = ""
    output_format: str = ""
    examples: list[dict] = Field(default_factory=list)
    constraints_text: str = ""
    supported_languages: list[str] = Field(default_factory=list)
    starter_code: dict[str, str] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    created_by_admin_id: str | None = None
    updated_by_admin_id: str | None = None


class PaginatedAdminChallengesData(BaseModel):
    items: list[AdminChallengeItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class StudentProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    college: str | None = Field(default=None, min_length=2, max_length=120)
    department: str | None = Field(default=None, min_length=2, max_length=120)
    year: str | None = Field(default=None, min_length=2, max_length=40)
    leetcode_username: str | None = Field(default=None, max_length=80)
    avatar_color: str | None = Field(default=None, min_length=4, max_length=16)

    @field_validator("name", "college", "department", "year")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("leetcode_username")
    @classmethod
    def clean_lc(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if cleaned and (len(cleaned) < 2 or any(ch.isspace() for ch in cleaned)):
            raise ValueError("LeetCode username must be >= 2 characters with no spaces.")
        return cleaned
