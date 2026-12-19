from datetime import date, datetime
import re
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.arena_config import LANGUAGE_MAP
from app.db.validators import (
    DEFAULT_CODING_TIME_BONUS_TIERS,
    validate_coding_time_bonus_tiers_config,
    validate_streak_milestones_config,
)
from app.schemas.competition import EarnedAchievementItem
from app.schemas.submission import AdminSubmissionItem, StudentSubmissionItem

LEETCODE_PROBLEM_HOSTS = frozenset({"leetcode.com", "www.leetcode.com"})
LEETCODE_PROBLEM_PATH_RE = re.compile(
    r"^/problems/(?P<slug>[a-z0-9-]+?)(?:/description)?/?$",
    re.IGNORECASE,
)


def parse_and_validate_leetcode_problem_url(raw_url: str) -> tuple[str, str]:
    """Validate canonical LeetCode problem URL and return (canonical_url, slug)."""
    if not isinstance(raw_url, str):
        raise ValueError("LeetCode problem URL must be a string.")
    cleaned = raw_url.strip()
    if not cleaned or len(cleaned) > 500 or any(ch.isspace() for ch in cleaned):
        raise ValueError("Enter a valid LeetCode problem URL without spaces.")
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() != "https":
        raise ValueError("LeetCode problem URL must start with https://.")
    if parsed.username or parsed.password or parsed.port is not None:
        raise ValueError("LeetCode problem URL host must be leetcode.com.")
    hostname = (parsed.hostname or "").lower()
    if hostname not in LEETCODE_PROBLEM_HOSTS:
        raise ValueError("Problem URL must belong to leetcode.com.")
    if parsed.query or parsed.fragment:
        raise ValueError("Enter clean LeetCode problem URL without query or fragment.")
    match = LEETCODE_PROBLEM_PATH_RE.match(parsed.path)
    if match is None:
        raise ValueError(
            "URL must match https://leetcode.com/problems/<problem-slug>/."
        )
    slug = match.group("slug").lower()
    return f"https://leetcode.com/problems/{slug}/", slug


# ---------------------------------------------------------------------------
# Admin Challenge Management
# ---------------------------------------------------------------------------
class AdminChallengeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    day_number: int | None = Field(default=None, ge=1, le=366)
    challenge_date: date | None = None
    save_to_pool: bool = False
    title: str = Field(..., min_length=2, max_length=200)
    leetcode_number: int = Field(default=0, ge=0, le=100000)
    leetcode_url: str = Field(..., min_length=15, max_length=500)
    difficulty: Literal["Easy", "Medium", "Hard"]
    topic: str = Field(default="General", min_length=2, max_length=120)
    estimated_time: str = Field(default="25 min", min_length=2, max_length=40)
    description: Annotated[
        str,
        Field(
            validation_alias=AliasChoices("description", "summary"),
            min_length=5,
            max_length=15000,
        ),
    ]
    hint: str = Field(default="", max_length=2000)
    input_format: str = Field(default="", max_length=4000)
    output_format: str = Field(default="", max_length=4000)
    examples: list[dict] | None = None
    constraints_text: str = Field(default="", max_length=4000)
    supported_languages: list[str] | None = None
    starter_code: dict[str, str] | None = None
    schedule_status: Literal["scheduled", "draft", "pool"] = "scheduled"
    internal_notes: str = Field(default="", max_length=2000)

    @field_validator("supported_languages")
    @classmethod
    def validate_supported_languages(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [lang.strip().lower() for lang in value if isinstance(lang, str) and lang.strip()]
        invalid = [lang for lang in cleaned if lang not in LANGUAGE_MAP]
        if invalid:
            raise ValueError(f"Unsupported language id(s): {', '.join(invalid)}")
        if not cleaned:
            raise ValueError("Select at least one supported programming language.")
        return cleaned

    @field_validator("title", "topic", "estimated_time", "description")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("leetcode_url")
    @classmethod
    def validate_problem_url(cls, value: str) -> str:
        canonical, _ = parse_and_validate_leetcode_problem_url(value)
        return canonical


class AdminChallengeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    day_number: int | None = Field(default=None, ge=1, le=366)
    challenge_date: date | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)
    leetcode_number: int | None = Field(default=None, ge=0, le=100000)
    leetcode_url: str | None = Field(default=None, min_length=15, max_length=500)
    difficulty: Literal["Easy", "Medium", "Hard"] | None = None
    topic: str | None = Field(default=None, min_length=2, max_length=120)
    estimated_time: str | None = Field(default=None, min_length=2, max_length=40)
    description: Annotated[
        str | None,
        Field(
            default=None,
            validation_alias=AliasChoices("description", "summary"),
            min_length=5,
            max_length=15000,
        ),
    ]
    hint: str | None = Field(default=None, max_length=2000)
    input_format: str | None = Field(default=None, max_length=4000)
    output_format: str | None = Field(default=None, max_length=4000)
    examples: list[dict] | None = None
    constraints_text: str | None = Field(default=None, max_length=4000)
    supported_languages: list[str] | None = None
    starter_code: dict[str, str] | None = None
    schedule_status: Literal["scheduled", "draft", "pool"] | None = None
    internal_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("supported_languages")
    @classmethod
    def validate_supported_languages(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [lang.strip().lower() for lang in value if isinstance(lang, str) and lang.strip()]
        invalid = [lang for lang in cleaned if lang not in LANGUAGE_MAP]
        if invalid:
            raise ValueError(f"Unsupported language id(s): {', '.join(invalid)}")
        if not cleaned:
            raise ValueError("Select at least one supported programming language.")
        return cleaned


class AdminChallengeReplaceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    confirm_replace: bool = False
    reason: str | None = Field(default=None, max_length=500)
    pool_challenge_id: str | None = Field(default=None, max_length=36)
    title: str | None = Field(default=None, min_length=2, max_length=200)
    leetcode_url: str | None = Field(default=None, min_length=15, max_length=500)
    difficulty: Literal["Easy", "Medium", "Hard"] | None = None
    topic: str | None = Field(default=None, min_length=2, max_length=120)
    estimated_time: str | None = Field(default=None, min_length=2, max_length=40)
    description: Annotated[
        str | None,
        Field(
            default=None,
            validation_alias=AliasChoices("description", "summary"),
            min_length=5,
            max_length=15000,
        ),
    ]
    hint: str | None = Field(default=None, max_length=2000)
    input_format: str | None = Field(default=None, max_length=4000)
    output_format: str | None = Field(default=None, max_length=4000)
    examples: list[dict] | None = None
    constraints_text: str | None = Field(default=None, max_length=4000)
    supported_languages: list[str] | None = None
    starter_code: dict[str, str] | None = None
    internal_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("leetcode_url")
    @classmethod
    def validate_replace_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        canonical, _ = parse_and_validate_leetcode_problem_url(value)
        return canonical

    @field_validator("supported_languages")
    @classmethod
    def validate_replace_langs(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [lang.strip().lower() for lang in value if isinstance(lang, str) and lang.strip()]
        invalid = [lang for lang in cleaned if lang not in LANGUAGE_MAP]
        if invalid:
            raise ValueError(f"Unsupported language id(s): {', '.join(invalid)}")
        if not cleaned:
            raise ValueError("Select at least one supported programming language.")
        return cleaned

    @field_validator("title", "topic", "estimated_time", "description")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("leetcode_url")
    @classmethod
    def validate_optional_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        canonical, _ = parse_and_validate_leetcode_problem_url(value)
        return canonical


# ---------------------------------------------------------------------------
# Admin Student Management
# ---------------------------------------------------------------------------
class AdminStudentListItem(BaseModel):
    id: str
    name: str
    email: str
    reg_no: str
    college: str
    department: str
    year: str
    leetcode_username: str
    account_status: Literal["active", "suspended"]
    created_at: datetime
    last_login_at: datetime | None = None
    accepted_challenges_count: int
    total_points: int
    current_streak: int


class PaginatedAdminStudentsData(BaseModel):
    items: list[AdminStudentListItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminStudentSubmissionSummary(BaseModel):
    total_submissions: int
    accepted_count: int
    pending_count: int
    rejected_count: int


class AdminStudentPointBreakdown(BaseModel):
    total_points: int
    difficulty_points: int
    time_bonus_points: int
    daily_login_points: int
    streak_bonus_points: int
    completion_bonus_points: int
    adjustment_points: int


class AdminStudentDetailData(BaseModel):
    student: AdminStudentListItem
    submission_summary: AdminStudentSubmissionSummary
    point_breakdown: AdminStudentPointBreakdown
    longest_streak: int
    daily_login_count: int
    achievements: list[EarnedAchievementItem]
    submissions_total: int
    submissions_page: int
    submissions_page_size: int
    submissions: list[StudentSubmissionItem]


class AdminStudentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    department: str | None = Field(default=None, min_length=2, max_length=120)
    year: str | None = Field(default=None, min_length=2, max_length=40)
    college: str | None = Field(default=None, min_length=2, max_length=120)
    leetcode_username: str | None = Field(default=None, max_length=80)

    @field_validator("name", "department", "year", "college")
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


class AdminStudentStatusChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Reason must contain at least 3 non-whitespace characters.")
        return cleaned


# ---------------------------------------------------------------------------
# Announcements
# ---------------------------------------------------------------------------
class AdminAnnouncementItem(BaseModel):
    id: str
    title: str
    message: str
    type: str
    status: Literal["draft", "published", "archived"]
    scheduled_for: datetime | None = None
    published_at: datetime | None = None
    archived_at: datetime | None = None
    created_by_admin_id: str | None = None
    updated_by_admin_id: str | None = None
    created_at: datetime
    updated_at: datetime


class PaginatedAdminAnnouncementsData(BaseModel):
    items: list[AdminAnnouncementItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminAnnouncementCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=200)
    message: str = Field(..., min_length=5, max_length=5000)
    type: str = Field(default="General", min_length=2, max_length=50)
    scheduled_for: datetime | None = None

    @field_validator("title", "message", "type")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must not be blank.")
        return cleaned


class AdminAnnouncementUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=200)
    message: str | None = Field(default=None, min_length=5, max_length=5000)
    type: str | None = Field(default=None, min_length=2, max_length=50)
    scheduled_for: datetime | None = None

    @field_validator("title", "message", "type")
    @classmethod
    def strip_opt(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must not be blank.")
        return cleaned


# ---------------------------------------------------------------------------
# Scoring Configuration Versioning
# ---------------------------------------------------------------------------
class TimeBonusIntervalSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    startTime: str
    endTime: str
    label: str | None = None
    bonus: int = Field(..., ge=0, le=1000)


class StreakMilestoneSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    days: int = Field(..., ge=1, le=365)
    bonus: int = Field(..., ge=0, le=10000)
    label: str | None = None


class CodingTimeBonusTierSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    min_seconds: int = Field(..., ge=0)
    max_seconds: int | None = Field(default=None, ge=0)
    bonus: int = Field(..., ge=0, le=10000)
    label: str | None = None


class ScoringConfigItem(BaseModel):
    id: str
    version: int
    easy_points: int
    medium_points: int
    hard_points: int
    login_points: int
    completion_bonus: int
    completion_bonus_enabled: bool
    coding_time_bonus_enabled: bool = True
    coding_time_bonus_tiers: list[dict] = Field(default_factory=list)
    streak_milestones: list[dict]
    time_bonus_intervals: list[dict] = Field(default_factory=list)
    is_active: bool
    created_at: datetime
    updated_at: datetime
    activated_at: datetime | None = None
    created_by_admin_id: str | None = None
    updated_by_admin_id: str | None = None
    activated_by_admin_id: str | None = None


class AdminScoringConfigCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    easy_points: int = Field(..., ge=0, le=10000)
    medium_points: int = Field(..., ge=0, le=10000)
    hard_points: int = Field(..., ge=0, le=10000)
    login_points: int = Field(..., ge=0, le=1000)
    completion_bonus: int = Field(default=0, ge=0, le=10000)
    completion_bonus_enabled: bool = False
    coding_time_bonus_enabled: bool = True
    coding_time_bonus_tiers: list[CodingTimeBonusTierSchema] | None = None
    streak_milestones: list[StreakMilestoneSchema]
    time_bonus_intervals: list[TimeBonusIntervalSchema] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_nested_schedules(self) -> "AdminScoringConfigCreateRequest":
        raw_tiers = (
            [item.model_dump() for item in self.coding_time_bonus_tiers]
            if self.coding_time_bonus_tiers is not None
            else [dict(t) for t in DEFAULT_CODING_TIME_BONUS_TIERS]
        )
        raw_milestones = [item.model_dump() for item in self.streak_milestones]
        validate_coding_time_bonus_tiers_config(raw_tiers)
        validate_streak_milestones_config(raw_milestones)
        return self


# ---------------------------------------------------------------------------
# Point Adjustments
# ---------------------------------------------------------------------------
class AdminPointAdjustmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: str = Field(..., min_length=1, max_length=36)
    amount: int = Field(..., ge=-10000, le=10000)
    reason: str = Field(..., min_length=3, max_length=500)
    note: str | None = Field(default=None, max_length=1000)
    idempotency_key: str | None = Field(default=None, min_length=3, max_length=96)

    @field_validator("amount")
    @classmethod
    def ensure_non_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("Point adjustment amount must be non-zero.")
        return value

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Reason must contain at least 3 non-whitespace characters.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdminPointAdjustmentItem(BaseModel):
    id: str
    student_id: str
    student_name: str
    student_reg_no: str
    admin_id: str
    admin_name: str
    point_transaction_id: str
    amount: int
    previous_points: int
    new_points: int
    reason: str
    note: str | None = None
    created_at: datetime


class PaginatedAdminPointAdjustmentsData(BaseModel):
    items: list[AdminPointAdjustmentItem]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Audit Logs & Admin Dashboard
# ---------------------------------------------------------------------------
class AdminAuditLogItem(BaseModel):
    id: str
    admin_id: str | None = None
    admin_name: str
    admin_role: str
    action: str
    module: str
    affected_record: str
    description: str
    reason: str | None = None
    created_at: datetime


class PaginatedAdminAuditLogsData(BaseModel):
    items: list[AdminAuditLogItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminExcelImportBatchItem(BaseModel):
    id: str
    filename: str
    admin_name: str
    total_non_empty_rows: int
    valid_rows_count: int
    assigned_count: int
    pooled_count: int
    replaced_count: int
    skipped_conflicts_count: int
    skipped_invalid_count: int
    missing_slots_remaining: int
    summary_message: str
    created_at: datetime


class AdminDailySubmissionPoint(BaseModel):
    day: int
    accepted: int = 0
    pending: int = 0
    rejected: int = 0


class AdminDashboardData(BaseModel):
    competition_name: str
    competition_status: Literal["upcoming", "active", "completed"]
    current_day: int
    total_days: int
    server_time_ist: datetime
    is_time_simulated: bool = False
    total_registered_students: int
    active_students: int
    suspended_students: int
    active_participants_count: int = 0
    assigned_challenges: int = 0
    scheduled_challenges: int
    draft_challenges: int
    published_challenges: int
    upcoming_challenges: int = 0
    missing_challenge_slots: int = 0
    pool_challenges_count: int = 0
    today_challenge_assigned: bool = False
    today_challenge_id: str | None = None
    today_challenge_title: str | None = None
    today_challenge_status: str = "unassigned"
    pending_submissions: int
    accepted_submissions: int
    rejected_submissions: int
    total_problems_solved: int = 0
    total_points_awarded: int
    daily_submission_series: list[AdminDailySubmissionPoint] = Field(default_factory=list)
    recent_admin_activity: list[AdminAuditLogItem]
    recent_submissions: list[AdminSubmissionItem]
    recent_imports: list[AdminExcelImportBatchItem] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Competition Settings
# ---------------------------------------------------------------------------
class AdminCompetitionSettingsItem(BaseModel):
    id: str
    competition_name: str
    tagline: str
    start_date: date
    end_date: date
    conclusion_date: date
    total_days: int
    winner_announcement_period: str
    timezone: str
    submission_window_start: str
    submission_window_end: str
    registration_enabled: bool
    event_status: Literal["upcoming", "active", "completed"]
    allow_admin_point_adjustments: bool
    leaderboard_frozen: bool
    supported_languages: list[str] = Field(default_factory=list)
    updated_at: datetime


class AdminCompetitionSettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    competition_name: str | None = Field(default=None, min_length=2, max_length=120)
    tagline: str | None = Field(default=None, min_length=2, max_length=255)
    start_date: date | None = None
    end_date: date | None = None
    conclusion_date: date | None = None
    winner_announcement_period: str | None = Field(default=None, min_length=2, max_length=120)
    registration_enabled: bool | None = None
    event_status: Literal["upcoming", "active", "completed"] | None = None
    allow_admin_point_adjustments: bool | None = None
    leaderboard_frozen: bool | None = None
    supported_languages: list[str] | None = None
    confirm_date_change: bool = False
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("supported_languages")
    @classmethod
    def validate_supported_languages(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [lang.strip().lower() for lang in value if isinstance(lang, str) and lang.strip()]
        invalid = [lang for lang in cleaned if lang not in LANGUAGE_MAP]
        if invalid:
            raise ValueError(f"Unsupported language id(s): {', '.join(invalid)}")
        if not cleaned:
            raise ValueError("Select at least one supported programming language.")
        return cleaned


class AdminDateChangePreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: date
    end_date: date


class AdminDateChangePreviewData(BaseModel):
    current_start_date: date
    current_end_date: date
    current_total_days: int
    proposed_start_date: date
    proposed_end_date: date
    proposed_total_days: int
    challenges_to_shift: int
    out_of_range_challenges: int
    affected_submissions_count: int
    affected_accepted_submissions_count: int
    requires_confirmation: bool
    requires_reason: bool
    can_apply: bool
    warnings: list[str]


class AdminScoringRecalculateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool = False
    reason: str | None = Field(default=None, max_length=500)


class AdminScoringRecalculatePreviewData(BaseModel):
    active_version: int
    affected_submissions_count: int
    affected_students_count: int
    total_delta_points: int
    applied: bool = False
    compensating_transactions_created: int = 0


# ---------------------------------------------------------------------------
# Excel Bulk Challenge Upload
# ---------------------------------------------------------------------------
class AdminExcelExistingChallengeInfo(BaseModel):
    challenge_id: str
    day_number: int
    challenge_date: date
    title: str
    difficulty: Literal["Easy", "Medium", "Hard"]
    leetcode_url: str
    submission_count: int = 0
    is_protected: bool = False
    protection_reason: str | None = None


class AdminExcelPreviewRow(BaseModel):
    excel_row: int
    sequence_index: int
    valid_sequence_index: int | None = None
    competition_day: int | None = None
    competition_date: date | None = None
    title: str
    leetcode_url: str
    slug: str | None = None
    difficulty: str
    topic: str = ""
    summary: str = ""
    input_format: str = ""
    output_format: str = ""
    constraints_text: str = ""
    example_input: str = ""
    example_output: str = ""
    example_explanation: str = ""
    supported_languages: list[str] = Field(default_factory=list)
    starter_code: dict[str, str] = Field(default_factory=dict)
    internal_notes: str = ""
    import_status: Literal[
        "Ready",
        "Conflict",
        "Protected Conflict",
        "Invalid",
        "Queued (Pool)",
        "Extra (Skipped)",
        "Extra (Invalid)",
    ]
    is_valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    existing_challenge: AdminExcelExistingChallengeInfo | None = None


class AdminExcelImportPreviewData(BaseModel):
    filename: str
    competition_start_date: date
    competition_end_date: date
    total_competition_days: int
    total_non_empty_rows: int
    blank_rows_ignored: int
    valid_problems_detected: int
    invalid_rows_count: int
    invalid_in_window_count: int
    problems_to_schedule: int
    pooled_count: int = 0
    conflicts_count: int
    replaceable_conflicts_count: int
    protected_conflicts_count: int
    remaining_empty_slots: int
    extra_problems_skipped: int
    workbook_errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    can_commit_cleanly: bool
    requires_conflict_decision: bool
    rows: list[AdminExcelPreviewRow] = Field(default_factory=list)


class AdminExcelImportCommitResult(BaseModel):
    batch_id: str | None = None
    imported_count: int
    created_count: int
    pooled_count: int = 0
    replaced_count: int
    skipped_conflicts_count: int
    skipped_invalid_count: int
    extra_problems_skipped: int
    remaining_empty_slots: int
    total_competition_days: int
    scheduled_days: list[int] = Field(default_factory=list)
    summary_message: str


# ---------------------------------------------------------------------------
# Safe Database Cleanup / Truncate Details
# ---------------------------------------------------------------------------
class AdminDatabaseCleanupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_phrase: str = Field(..., min_length=1, max_length=64)


class AdminDatabaseCleanupResult(BaseModel):
    operation: Literal[
        "submissions_and_communications",
        "all_student_data",
        "reset_all_event_data",
    ]
    status: Literal["completed"]
    executed_at_utc: datetime
    executed_at_ist: datetime
    admin_id: str
    admin_name: str
    audit_log_id: str | None = None
    total_deleted: int
    deleted_counts: dict[str, int]
    preserved_counts: dict[str, int]
    post_cleanup_verified: bool
    policy_notes: list[str]


class AdminTruncateProblemsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_phrase: str = Field(..., min_length=1, max_length=64)
    confirm_execute: bool = True

    @field_validator("confirm_execute")
    @classmethod
    def must_confirm(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Final confirmation is required to truncate problems.")
        return True


class AdminTruncateProblemsResult(BaseModel):
    operation: Literal["future_problems", "all_problems"]
    status: Literal["completed"]
    executed_at_utc: datetime
    executed_at_ist: datetime
    admin_id: str
    admin_name: str
    audit_log_id: str
    deleted_count: int
    archived_count: int
    cleared_days: list[int] = Field(default_factory=list)
    preserved_counts: dict[str, int]
    post_truncate_verified: bool
    summary_message: str

