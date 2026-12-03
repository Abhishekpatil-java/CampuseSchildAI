from functools import lru_cache
import secrets

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "CampusShield AI"
    database_url: str = "sqlite:///./campusshield.db"
    jwt_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    access_token_minutes: int = 45
    upload_dir: str = "storage/uploads"
    evidence_dir: str = "storage/evidence"
    max_upload_mb: int = 300
    detection_confidence: float = 0.35
    crowd_threshold: int = 8
    frame_interval: int = 12
    yolo_model_path: str = "ai_engine/models/yolo11n.pt"
    frontend_origin: str = "http://127.0.0.1:5173"
    bootstrap_admin_email: str | None = None
    bootstrap_admin_name: str | None = None
    bootstrap_admin_password: str | None = None

    @field_validator("jwt_secret", mode="before")
    @classmethod
    def replace_empty_secret(cls, value):
        if not value or str(value).startswith("replace-with-"):
            return secrets.token_urlsafe(48)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
