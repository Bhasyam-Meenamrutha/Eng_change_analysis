from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_ENV: Literal["dev", "development"] = "dev"
    LOG_LEVEL: str = "INFO"

    AUTH_ALLOWED_ORIGIN: str = ""
    AUTH_SESSION_SECRET: str = ""
    AUTH_SESSION_TTL_SECONDS: int = Field(default=28800, gt=0)
    AUTH_SECRET_CACHE_TTL_SECONDS: int = Field(default=300, gt=0)
    AUTH_ACCOUNT_SECRET_VERSION: str = ""

    # Database (single APP_ENV switch: SQLite locally in dev, Postgres required in development)
    DATABASE_URL: str = ""
    DB_HOST: str = ""
    DB_PORT: int = Field(default=5432, ge=1, le=65535)
    DB_NAME: str = "ford_forge"
    DB_USER: str = "postgres"
    DB_PASSWORD: str = ""

    # Object storage (single APP_ENV switch: local disk in dev, GCS required in development)
    GCS_BUCKET: str = ""
    LOCAL_STORAGE_DIR: str = str(REPO_ROOT / "backend" / "local_storage")
    MAX_UPLOAD_MB: int = Field(default=25, gt=0)
    MAX_CAD_UPLOAD_MB: int = Field(default=50, gt=0)

    GOOGLE_CLOUD_PROJECT: str = ""
    GOOGLE_CLOUD_LOCATION: str = "global"
    GOOGLE_GENAI_USE_VERTEXAI: bool = False
    VERTEX_AI_LOCATION: str = "global"
    VERTEX_AI_MODEL: str = "gemini-3-flash-preview"
    VERTEX_EMBEDDING_MODEL: str = "gemini-embedding-001"
    RAG_GENERATION_MODEL: str = "gemini-3-flash-preview"
    BIGQUERY_CHAT_TABLE: str = ""

    # Used ONLY when APP_ENV == "dev"; ignored in "development"
    DEV_USER_DESIGN_ENGINEER_USERNAME: Optional[str] = None
    DEV_USER_DESIGN_ENGINEER_PASSWORD: Optional[str] = None
    DEV_USER_ENGINEERING_MANAGER_USERNAME: Optional[str] = None
    DEV_USER_ENGINEERING_MANAGER_PASSWORD: Optional[str] = None
    DEV_USER_CHIEF_ENGINEER_USERNAME: Optional[str] = None
    DEV_USER_CHIEF_ENGINEER_PASSWORD: Optional[str] = None

    @model_validator(mode="after")
    def validate_env_requirements(self) -> "Settings":
        if not self.AUTH_SESSION_SECRET:
            if self.APP_ENV == "dev":
                self.AUTH_SESSION_SECRET = "local-dev-ephemeral-session-key"
            else:
                raise ValueError(
                    "AUTH_SESSION_SECRET is required when APP_ENV=development."
                )

        if self.APP_ENV == "dev" and not self.AUTH_ALLOWED_ORIGIN:
            self.AUTH_ALLOWED_ORIGIN = "http://localhost:5173"

        if self.APP_ENV == "development":
            if not self.AUTH_ACCOUNT_SECRET_VERSION.strip():
                raise ValueError(
                    "AUTH_ACCOUNT_SECRET_VERSION is required when APP_ENV=development."
                )
            origin = self.AUTH_ALLOWED_ORIGIN.strip()
            if not origin or not origin.startswith(("https://", "http://")):
                raise ValueError(
                    "A valid AUTH_ALLOWED_ORIGIN is required when APP_ENV=development."
                )
            if not self.GCS_BUCKET.strip():
                raise ValueError("GCS_BUCKET is required when APP_ENV=development.")
            has_db_url = bool(self.DATABASE_URL.strip())
            has_pg_parts = bool(
                self.DB_HOST.strip()
                and self.DB_NAME.strip()
                and self.DB_USER.strip()
                and self.DB_PASSWORD
            )
            if not has_db_url and not has_pg_parts:
                raise ValueError(
                    "DB_HOST/DB_NAME/DB_USER/DB_PASSWORD (or DATABASE_URL) are required when APP_ENV=development."
                )

        return self

    @property
    def is_dev(self) -> bool:
        return self.APP_ENV == "dev"

    @property
    def auth_provider_name(self) -> Literal["env_dev", "secret_manager"]:
        return "env_dev" if self.is_dev else "secret_manager"

    @property
    def cookie_secure(self) -> bool:
        return self.APP_ENV == "development"


def load_settings() -> Settings:
    return Settings()
