from __future__ import annotations

from functools import lru_cache
from typing import Literal
from uuid import UUID

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MineLoop CRM API"
    environment: Literal["development", "staging", "production", "test"] = "development"
    gemini_api_key: str = Field(default="", repr=False)
    deepgram_api_key: str = Field(default="", repr=False)
    deepgram_stt_model: str = Field(default="nova-3")
    deepgram_tts_model: str = Field(default="aura-2-thalia-en")
    log_level: str = "INFO"

    # Neon PostgreSQL (DB only — pooled URL for runtime, direct URL for Alembic migrations)
    database_url: str = Field(
        default="sqlite+aiosqlite:///./mineloop_dev.db",
        alias="DATABASE_URL",
    )
    direct_url: str | None = Field(default=None, alias="DIRECT_URL")

    # First-party FastAPI Session Auth (PBKDF2-HMAC-SHA256 + signed HttpOnly JWT cookies)
    auth_mode: Literal["session", "dev"] = Field(default="session", alias="CRM_AUTH_MODE")
    super_admin_id: UUID | None = Field(default=None, alias="CRM_SUPER_ADMIN_ID")
    session_secret: str = Field(
        default="dev-only-change-in-production-min-32-bytes-key",
        alias="CRM_SESSION_SECRET",
    )
    session_cookie_name: str = "mineloop_session"
    session_ttl_hours: int = 24
    cookie_secure: bool = Field(default=False, alias="CRM_COOKIE_SECURE")

    # Generic S3-Compatible Evidence Storage (Cloudflare R2 / AWS S3 / MinIO)
    s3_endpoint_url: str | None = Field(default=None, alias="S3_ENDPOINT_URL")
    s3_region: str = Field(default="ap-south-1", alias="S3_REGION")
    s3_bucket_evidence: str = Field(default="mineloop-evidence", alias="S3_BUCKET_EVIDENCE")
    s3_access_key_id: str | None = Field(default=None, alias="S3_ACCESS_KEY_ID")
    s3_secret_access_key: str | None = Field(default=None, alias="S3_SECRET_ACCESS_KEY")
    presign_ttl_seconds: int = 300

    # Public URLs & CORS
    public_base_url: str = Field(
        default="http://localhost:3000",
        alias="CRM_PUBLIC_BASE_URL",
    )
    cors_origins_raw: str = Field(
        default="http://localhost:3000",
        alias="CRM_CORS_ORIGINS",
    )

    # Buyer notifications (WhatsApp Cloud API or wa.me fallback)
    whatsapp_mode: Literal["wa_me", "cloud_api", "disabled"] = Field(
        default="wa_me",
        alias="WHATSAPP_MODE",
    )
    whatsapp_api_token: str | None = Field(default=None, alias="WHATSAPP_API_TOKEN")
    whatsapp_phone_number_id: str | None = Field(
        default=None,
        alias="WHATSAPP_PHONE_NUMBER_ID",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
