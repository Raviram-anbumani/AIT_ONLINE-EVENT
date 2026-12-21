from datetime import date, datetime
import re
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

ALLOWED_LEETCODE_HOSTS = frozenset({"leetcode.com", "www.leetcode.com"})
PROBLEM_SUBMISSION_PATH_RE = re.compile(
    r"^/problems/(?P<slug>[a-z0-9-]+?)/submissions/(?P<sub_id>\d{1,32})/?$",
    re.IGNORECASE,
)
DETAIL_SUBMISSION_PATH_RE = re.compile(
    r"^/submissions/detail/(?P<sub_id>\d{1,32})/?$",
    re.IGNORECASE,
)


def parse_and_validate_leetcode_submission_url(raw_url: str) -> tuple[str, str]:
    """
    Validate strict LeetCode submission URL structure and return (canonical_url, submission_id).
    Rejects non-HTTPS schemes, non-LeetCode domains, userinfo/port tricks, query strings,
    fragments, and problem URLs without a numeric submission ID.
    """
    if not isinstance(raw_url, str):
        raise ValueError("Submission URL must be a string.")

    cleaned = raw_url.strip()
    if not cleaned or len(cleaned) > 500 or any(ch.isspace() for ch in cleaned):
        raise ValueError("Enter a valid LeetCode submission URL without spaces.")

    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() != "https":
        raise ValueError("Submission URL must start with https://.")
    if parsed.username or parsed.password or parsed.port is not None:
        raise ValueError("Submission URL host must be leetcode.com.")

    hostname = (parsed.hostname or "").lower()
    if hostname not in ALLOWED_LEETCODE_HOSTS:
        raise ValueError("Submission URL must belong to leetcode.com.")
    if parsed.query or parsed.fragment:
        raise ValueError(
            "Enter the clean LeetCode submission URL without query parameters or fragments."
        )

    path = parsed.path
    match = PROBLEM_SUBMISSION_PATH_RE.match(path) or DETAIL_SUBMISSION_PATH_RE.match(path)
    if match is None:
        raise ValueError(
            "URL must be a valid LeetCode submission link, e.g. "
            "https://leetcode.com/problems/<slug>/submissions/<id>/."
        )

    sub_id = match.group("sub_id")
    slug = match.groupdict().get("slug")
    if slug:
        canonical_url = f"https://leetcode.com/problems/{slug.lower()}/submissions/{sub_id}/"
    else:
        canonical_url = f"https://leetcode.com/submissions/detail/{sub_id}/"

    return canonical_url, sub_id


class StudentSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    challenge_id: str = Field(..., min_length=1, max_length=64)
    leetcode_username: Annotated[
        str | None,
        Field(
            default=None,
            validation_alias=AliasChoices("leetcode_username", "leetcodeUsername"),
            max_length=80,
        ),
    ]
    submission_url: Annotated[
        str,
        Field(
            validation_alias=AliasChoices(
                "submission_url", "leetcode_url", "submissionUrl"
            ),
            min_length=10,
            max_length=500,
        ),
    ]

    @field_validator("challenge_id")
    @classmethod
    def clean_challenge_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("challenge_id is required.")
        return cleaned

    @field_validator("leetcode_username")
    @classmethod
    def clean_leetcode_username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) < 2 or any(ch.isspace() for ch in cleaned):
            raise ValueError(
                "LeetCode username must be at least 2 characters without spaces."
            )
        return cleaned

    @field_validator("submission_url")
    @classmethod
    def validate_submission_url(cls, value: str) -> str:
        canonical_url, _ = parse_and_validate_leetcode_submission_url(value)
        return canonical_url


class StudentSubmissionItem(BaseModel):
    id: str
    challenge_id: str
    challenge_title: str
    difficulty: str
    competition_day: int
    competition_date: date | None = None
    submission_mode: Literal["leetcode_url", "coding_arena"] = "coding_arena"
    coding_session_id: str | None = None
    programming_language: str | None = None
    source_code: str | None = None
    attempt_number: int
    status: Literal["pending", "accepted", "rejected", "superseded"]
    verification_status: Literal[
        "PENDING_REVIEW", "ACCEPTED", "REJECTED", "SUPERSEDED"
    ] = "PENDING_REVIEW"
    is_latest: bool = True
    superseded_by_id: str | None = None
    submitted_at: datetime
    submitted_at_ist: datetime
    within_window: bool
    active_solving_seconds: int = 0
    exit_modal_seconds: int = 0
    total_time_seconds: int = 0
    elapsed_seconds_at_submit: int = 0
    exit_count_at_submit: int = 0
    reviewed_at: datetime | None = None
    reviewed_at_ist: datetime | None = None
    rejection_reason: str | None = None
    awarded_difficulty_points: int = 0
    awarded_time_bonus: int = 0
    expected_difficulty_points: int = 0
    expected_time_bonus: int = 0
    expected_solve_total: int = 0
    scoring_config_version: int | None = None


class PaginatedStudentSubmissionsData(BaseModel):
    items: list[StudentSubmissionItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminSubmissionItem(BaseModel):
    id: str
    student_id: str
    student_name: str
    student_reg_no: str
    leetcode_username: str
    challenge_id: str
    challenge_title: str
    challenge_leetcode_url: str = ""
    difficulty: str
    competition_day: int
    competition_date: date | None = None
    submission_mode: Literal["leetcode_url", "coding_arena"] = "leetcode_url"
    coding_session_id: str | None = None
    programming_language: str | None = None
    source_code: str | None = None
    submission_url: str | None = None
    leetcode_submission_id: str | None = None
    attempt_number: int
    status: Literal["pending", "accepted", "rejected", "superseded"]
    verification_status: Literal[
        "PENDING_REVIEW", "ACCEPTED", "REJECTED", "SUPERSEDED"
    ] = "PENDING_REVIEW"
    is_latest: bool = True
    superseded_by_id: str | None = None
    version_count: int = 1
    submitted_at: datetime
    submitted_at_ist: datetime
    within_window: bool
    window_override_approved: bool
    active_solving_seconds: int = 0
    exit_modal_seconds: int = 0
    total_time_seconds: int = 0
    elapsed_seconds_at_submit: int = 0
    exit_count_at_submit: int = 0
    student_exits_used: int = 0
    student_exits_remaining: int = 3
    session_started_at: datetime | None = None
    session_ended_at: datetime | None = None
    proctoring_events: list[dict] = Field(default_factory=list)
    reviewed_at: datetime | None = None
    reviewed_at_ist: datetime | None = None
    reviewed_by_admin_id: str | None = None
    reviewed_by_admin_name: str | None = None
    rejection_reason: str | None = None
    reviewer_note: str | None = None
    awarded_difficulty_points: int = 0
    awarded_time_bonus: int = 0
    expected_difficulty_points: int = 0
    expected_time_bonus: int = 0
    expected_solve_total: int = 0
    scoring_config_version: int | None = None


class PaginatedAdminSubmissionsData(BaseModel):
    items: list[AdminSubmissionItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminAcceptSubmissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_note: str | None = Field(default=None, max_length=1000)
    confirm_out_of_window_override: bool = False
    override_reason: str | None = Field(default=None, max_length=500)

    @field_validator("reviewer_note", "override_reason")
    @classmethod
    def strip_optional_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdminRejectSubmissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rejection_reason: str = Field(..., min_length=3, max_length=500)
    reviewer_note: str | None = Field(default=None, max_length=1000)

    @field_validator("rejection_reason")
    @classmethod
    def validate_rejection_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError(
                "Rejection reason must contain at least 3 non-whitespace characters."
            )
        return cleaned

    @field_validator("reviewer_note")
    @classmethod
    def strip_optional_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
