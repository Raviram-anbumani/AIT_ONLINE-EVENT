from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.arena_config import (
    LANGUAGE_MAP,
    MAX_EXITS_PER_CHALLENGE,
    MAX_SOURCE_CODE_BYTES,
)
from app.schemas.competition import StudentChallengePublic, SubmissionWindowInfo
from app.schemas.submission import StudentSubmissionItem

ArenaEventType = Literal[
    "RULES_ACCEPTED",
    "ARENA_ENTERED",
    "FULLSCREEN_GRANTED",
    "FULLSCREEN_EXIT",
    "TAB_HIDDEN",
    "TAB_VISIBLE",
    "WINDOW_BLUR",
    "WINDOW_FOCUS",
    "NAVIGATION_ATTEMPT",
    "DRAFT_SAVED",
    "TIMER_PAUSED",
    "TIMER_RESUMED",
    "SUBMISSION_CREATED",
    "EXIT_CANCELLED",
    "EXIT_CONFIRMED",
    "ATTEMPTS_EXHAUSTED",
    "COMPLETED_ACCEPTED",
]

ArenaDisplayStatus = Literal[
    "NOT_STARTED",
    "INSTRUCTIONS_PENDING",
    "IN_PROGRESS",
    "PENDING_ADMIN_VERIFICATION",
    "REJECTED_RETRY_AVAILABLE",
    "COMPLETED_ACCEPTED",
    "ATTEMPTS_EXHAUSTED",
    "WINDOW_CLOSED",
]

CodingSessionStatusLiteral = Literal[
    "READY",
    "ACTIVE",
    "PAUSED",
    "EXITED_UNSUCCESSFUL",
    "COMPLETED_ACCEPTED",
    "ATTEMPTS_EXHAUSTED",
]


class SupportedLanguageInfo(BaseModel):
    id: str
    label: str
    monaco_id: str
    extension: str
    starter_code: str


class ChallengeExampleItem(BaseModel):
    input: str = ""
    output: str = ""
    explanation: str | None = None


class CodingSessionEventItem(BaseModel):
    id: str
    event_type: str
    event_timestamp: datetime
    event_timestamp_ist: datetime
    elapsed_seconds_snapshot: int
    active_seconds_snapshot: int
    metadata: dict | None = None


class CodingSessionSummaryItem(BaseModel):
    id: str
    student_id: str
    challenge_id: str
    competition_day: int
    session_number: int
    status: CodingSessionStatusLiteral
    rules_version: str
    rules_accepted: bool
    rules_accepted_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    active_duration_seconds: int
    away_duration_seconds: int
    total_elapsed_seconds: int
    accumulated_active_seconds_all_sessions: int = 0
    accumulated_exit_modal_seconds_all_sessions: int = 0
    accumulated_total_time_seconds_all_sessions: int = 0
    fullscreen_exit_count: int
    visibility_hidden_count: int
    blur_count: int
    current_language: str
    drafts: dict[str, str]
    events: list[CodingSessionEventItem] = Field(default_factory=list)


class ArenaChallengeOverviewData(BaseModel):
    challenge: StudentChallengePublic
    competition_status: Literal["upcoming", "active", "completed"]
    window: SubmissionWindowInfo | None = None
    arena_status: ArenaDisplayStatus
    max_exits: int = MAX_EXITS_PER_CHALLENGE
    exits_used: int
    exits_remaining: int
    accumulated_active_seconds: int = 0
    accumulated_exit_modal_seconds: int = 0
    accumulated_total_time_seconds: int = 0
    accumulated_elapsed_seconds: int = 0
    rules_version: str
    consent_statement: str
    assessment_rules: list[str]
    supported_languages: list[SupportedLanguageInfo]
    active_session: CodingSessionSummaryItem | None = None
    session_history: list[CodingSessionSummaryItem] = Field(default_factory=list)
    submissions: list[StudentSubmissionItem] = Field(default_factory=list)
    can_start_or_resume: bool
    block_reason: str | None = None


class ArenaConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accepted_rules: bool
    rules_version: str = Field(default="2026.1", min_length=1, max_length=32)
    preferred_language: str | None = Field(default=None, max_length=24)

    @field_validator("accepted_rules")
    @classmethod
    def must_accept(cls, value: bool) -> bool:
        if not value:
            raise ValueError(
                "You must accept the assessment instructions and rules before entering the arena."
            )
        return True

    @field_validator("preferred_language")
    @classmethod
    def validate_lang(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if cleaned not in LANGUAGE_MAP:
            raise ValueError(f"Unsupported programming language: {value}")
        return cleaned


class ArenaDraftSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: str = Field(..., min_length=1, max_length=24)
    source_code: str = Field(...)
    active_language: bool = True

    @field_validator("language")
    @classmethod
    def validate_lang(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in LANGUAGE_MAP:
            raise ValueError(f"Unsupported programming language: {value}")
        return cleaned

    @field_validator("source_code")
    @classmethod
    def validate_code_size(cls, value: str) -> str:
        if len(value.encode("utf-8")) > MAX_SOURCE_CODE_BYTES:
            raise ValueError(
                f"Source code exceeds maximum size limit of {MAX_SOURCE_CODE_BYTES} bytes."
            )
        return value


class ArenaEventLogRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_type: Literal[
        "FULLSCREEN_GRANTED",
        "FULLSCREEN_EXIT",
        "TAB_HIDDEN",
        "TAB_VISIBLE",
        "WINDOW_BLUR",
        "WINDOW_FOCUS",
        "NAVIGATION_ATTEMPT",
        "TIMER_PAUSED",
        "TIMER_RESUMED",
        "EXIT_CANCELLED",
        "HEARTBEAT",
    ]
    is_fullscreen: bool = True
    is_visible: bool = True
    metadata: dict | None = None


class ArenaExitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_exit: bool = True
    language: str | None = Field(default=None, max_length=24)
    source_code: str | None = None
    reason: str | None = Field(default=None, max_length=255)
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=120)

    @field_validator("confirm_exit")
    @classmethod
    def must_confirm_exit(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Exit confirmation is required to end the session.")
        return True

    @field_validator("language")
    @classmethod
    def clean_lang(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if cleaned not in LANGUAGE_MAP:
            raise ValueError(f"Unsupported programming language: {value}")
        return cleaned

    @field_validator("source_code")
    @classmethod
    def validate_code_size(cls, value: str | None) -> str | None:
        if value is not None and len(value.encode("utf-8")) > MAX_SOURCE_CODE_BYTES:
            raise ValueError("Source code exceeds maximum allowed size.")
        return value


class ArenaSubmitCodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: str = Field(..., min_length=1, max_length=24)
    source_code: str = Field(..., min_length=1)
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=120)

    @field_validator("language")
    @classmethod
    def validate_lang(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in LANGUAGE_MAP:
            raise ValueError(f"Unsupported programming language: {value}")
        return cleaned

    @field_validator("source_code")
    @classmethod
    def validate_non_empty_code(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Source code cannot be empty.")
        if len(value.encode("utf-8")) > MAX_SOURCE_CODE_BYTES:
            raise ValueError(
                f"Source code exceeds maximum size limit of {MAX_SOURCE_CODE_BYTES} bytes."
            )
        return value
