from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = BACKEND_ROOT / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables / backend/.env."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "Dec&Dash API"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: Literal["development", "test", "production"] = "development"

    DATABASE_URL: str = (
        "mysql+pymysql://root:@127.0.0.1:3306/decanddash?charset=utf8mb4"
    )

    JWT_SECRET_KEY: str = "dev-insecure-access-secret-change-in-production"
    JWT_REFRESH_SECRET_KEY: str = "dev-insecure-refresh-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    REMEMBER_ME_REFRESH_DAYS: int = 30

    FRONTEND_ORIGINS: str = "http://127.0.0.1:5173,http://localhost:5173"
    TIMEZONE: str = "Asia/Kolkata"

    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    ENABLE_DEV_CLOCK_OVERRIDE: bool = True
    ENABLE_DEMO_LOGIN: bool = True

    @field_validator("TIMEZONE")
    @classmethod
    def ensure_timezone(cls, value: str) -> str:
        return value.strip() or "Asia/Kolkata"

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def allow_dev_clock_override(self) -> bool:
        return not self.is_production and self.ENABLE_DEV_CLOCK_OVERRIDE

    @property
    def allow_demo_login(self) -> bool:
        return not self.is_production and self.ENABLE_DEMO_LOGIN

    @property
    def frontend_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.FRONTEND_ORIGINS.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
