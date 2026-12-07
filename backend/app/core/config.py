from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "EyeSecure"
    app_env: str = "development"
    app_debug: bool = True
    app_secret_key: str = "development-only-change-me"

    database_url: str = "postgresql+psycopg://postgres:password@localhost:5432/eyesecure"

    session_cookie_name: str = "eyesecure_session"
    csrf_cookie_name: str = "eyesecure_csrf"
    session_cookie_secure: bool = False
    session_cookie_samesite: str = "lax"
    session_max_age: int = Field(default=28800, gt=0)

    storage_path: str = "storage"
    max_storage_gb: int = Field(default=100, gt=0)
    storage_reserve_gb: int = Field(default=5, ge=0)
    recording_retention_days: int = Field(default=14, gt=0)
    ffmpeg_binary: str = "ffmpeg"
    ffprobe_binary: str = "ffprobe"

    frontend_origin: str = "http://localhost:8000"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_postgres_url(cls, value):
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return value.replace("postgres://", "postgresql+psycopg://", 1)
            if value.startswith("postgresql://"):
                return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @model_validator(mode="after")
    def validate_production_settings(self):
        if self.app_env.lower() == "production":
            errors = []

            if self.app_secret_key == "development-only-change-me" or len(self.app_secret_key) < 32:
                errors.append("Production requires an app secret key of at least 32 characters.")

            if self.app_debug:
                errors.append("Debug mode must be disabled in production.")

            if not self.session_cookie_secure:
                errors.append("Secure session cookies must be enabled in production.")

            if self.frontend_origin.startswith("http://"):
                errors.append("Production frontend origin must use HTTPS.")

            if "password@localhost" in self.database_url:
                errors.append("Production database URL must not use the default credentials.")

            if errors:
                raise ValueError(" ".join(errors))

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
