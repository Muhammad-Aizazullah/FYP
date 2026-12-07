from functools import lru_cache

from pydantic import Field, model_validator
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

    ai_indexing_enabled: bool = False
    clip_model_id: str = "openai/clip-vit-base-patch32"
    ai_model_local_only: bool = False
    ai_frame_interval_seconds: int = Field(default=10, ge=1, le=300)
    ai_max_frames_per_recording: int = Field(default=500, ge=1, le=5000)
    ai_max_upload_mb: int = Field(default=10, ge=1, le=50)

    object_detection_enabled: bool = False
    yolo_model_path: str = "yolov8n.pt"
    object_detection_local_only: bool = False
    object_detection_confidence: float = Field(default=0.35, ge=0.05, le=0.95)
    object_detection_frame_interval_seconds: int = Field(default=5, ge=1, le=300)
    object_detection_max_frames: int = Field(default=500, ge=1, le=5000)

    frontend_origin: str = "http://127.0.0.1:5173"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""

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
