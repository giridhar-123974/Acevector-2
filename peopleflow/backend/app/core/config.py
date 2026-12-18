"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized PeopleFlow backend settings."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "PeopleFlow"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    SECRET_KEY: str = Field(
        default="peopleflow-dev-secret-key-change-in-production-min-32-chars",
        min_length=16,
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Default uses PostgreSQL; local dev/tests can override with sqlite:///./peopleflow.db
    DATABASE_URL: str = "sqlite:///./peopleflow.db"

    # AI / LLM provider abstraction
    AI_PROVIDER: str = "mock"  # mock | openai | gemini | openai_compatible
    AI_MODEL: str = "gpt-4o-mini"
    AI_API_KEY: str = ""
    AI_BASE_URL: str = ""
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSIONS: int = 384

    # Compliance / DSAR
    DSAR_DEFAULT_DEADLINE_DAYS: int = 30

    # File storage
    UPLOAD_DIR: str = "../documents/uploads"
    MAX_UPLOAD_SIZE_MB: int = 10

    # Integrations (optional; empty means mock adapter mode)
    KEKA_API_BASE_URL: str = ""
    KEKA_API_KEY: str = ""
    KEKA_COMPANY_ID: str = ""
    GOOGLE_SHEETS_CREDENTIALS_JSON: str = ""
    GOOGLE_SHEETS_SPREADSHEET_ID: str = ""
    GOOGLE_APPS_SCRIPT_WEBHOOK_URL: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@peopleflow.local"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
