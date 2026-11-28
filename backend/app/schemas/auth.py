import re
from typing import Annotated

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.security import validate_password_strength
from app.schemas.admin import AdminPublicProfile
from app.schemas.student import StudentPublicProfile

REG_NO_PATTERN = re.compile(r"^[A-Za-z0-9]{5,20}$")


class StudentRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    name: Annotated[
        str,
        Field(
            validation_alias=AliasChoices("name", "full_name"),
            min_length=2,
            max_length=120,
        ),
    ]
    email: EmailStr
    reg_no: Annotated[
        str,
        Field(
            validation_alias=AliasChoices("reg_no", "regNo"),
            min_length=5,
            max_length=20,
        ),
    ]
    department: str = Field(..., min_length=2, max_length=120)
    year: str = Field(..., min_length=2, max_length=40)
    college: str = Field(default="SVCE", min_length=2, max_length=120)
    leetcode_username: Annotated[
        str | None,
        Field(
            default=None,
            validation_alias=AliasChoices("leetcode_username", "leetcodeUsername"),
            max_length=80,
        ),
    ]
    password: str = Field(..., min_length=1, max_length=128)
    confirm_password: Annotated[
        str,
        Field(
            validation_alias=AliasChoices("confirm_password", "confirmPassword"),
            min_length=1,
            max_length=128,
        ),
    ]

    @field_validator("name", "department", "year", "college")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        normalized = str(value).strip().lower()
        if not normalized.endswith("@svce.ac.in"):
            raise ValueError(
                "Please use your official @svce.ac.in college email address."
            )
        return normalized

    @field_validator("reg_no")
    @classmethod
    def validate_reg_no(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not REG_NO_PATTERN.match(cleaned):
            raise ValueError(
                "Registration number must be 5 to 20 alphanumeric characters."
            )
        return cleaned

    @field_validator("leetcode_username")
    @classmethod
    def validate_leetcode_username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return ""
        if len(cleaned) < 2 or any(ch.isspace() for ch in cleaned):
            raise ValueError(
                "LeetCode username must be at least 2 characters without spaces."
            )
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        return validate_password_strength(value)

    @model_validator(mode="after")
    def verify_passwords_match(self) -> "StudentRegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match.")
        return self


class StudentLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    email: Annotated[
        str,
        Field(
            validation_alias=AliasChoices("email", "identifier"),
            min_length=2,
            max_length=255,
        ),
    ]
    password: str = Field(..., min_length=1, max_length=128)
    remember: bool = False

    @field_validator("email")
    @classmethod
    def strip_identifier(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Email or login identifier is required.")
        return cleaned


class AdminLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    remember: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str | None = Field(default=None, min_length=10, max_length=512)


class TokenPairData(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_expires_in: int
    session_id: str


class StudentAuthData(BaseModel):
    student: StudentPublicProfile
    tokens: TokenPairData


class StudentMeData(BaseModel):
    student: StudentPublicProfile


class AdminAuthData(BaseModel):
    admin: AdminPublicProfile
    permissions: list[str]
    tokens: TokenPairData


class AdminMeData(BaseModel):
    admin: AdminPublicProfile
    permissions: list[str]


class RbacStatusData(BaseModel):
    admin_id: str
    role: str
    checked_scope: str
    permissions: list[str]
