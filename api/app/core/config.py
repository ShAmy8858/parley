"""Settings, read once at startup. The app refuses to start when a required one is missing."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ALERT_HOSTS = ("hooks.slack.com", "discord.com", "discordapp.com")
DEFAULT_DATABASE_URL = "sqlite+aiosqlite:///./parley.db"


def normalize_database_url(value: str) -> str:
    """Hosts hand out postgres:// URLs; SQLAlchemy needs the async driver named."""
    if value.startswith("postgres://"):
        value = "postgresql://" + value.removeprefix("postgres://")
    if value.startswith("postgresql://"):
        value = "postgresql+psycopg://" + value.removeprefix("postgresql://")
    return value


class DatabaseSettings(BaseSettings):
    """Only the database URL, for Alembic, which must not need the app's secrets."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = DEFAULT_DATABASE_URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = DEFAULT_DATABASE_URL
    web_origins: str = "http://localhost:3000"
    public_web_url: str = "http://localhost:3000"

    conversation_secret: SecretStr = Field(min_length=32)
    admin_token: SecretStr = Field(min_length=24)

    groq_api_key: SecretStr | None = None
    groq_extract_model: str = "openai/gpt-oss-120b"
    groq_reply_model: str = "openai/gpt-oss-20b"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_timeout_seconds: float = 8.0
    llm_daily_call_limit: int = 3000
    # Reasoning models (gpt-oss, Gemini 3) spend part of this on hidden reasoning before
    # they answer; at 400 they ran out before writing anything.
    llm_max_output_tokens: int = 1024

    hubspot_token: SecretStr | None = None
    hubspot_pipeline: str = "default"
    hubspot_stage_hot: str = "qualifiedtobuy"
    hubspot_stage_warm: str = "appointmentscheduled"
    hubspot_stage_cold: str = "appointmentscheduled"
    hubspot_timeout_seconds: float = 10.0

    alert_webhook_url: SecretStr | None = None

    telegram_bot_token: SecretStr | None = None
    telegram_webhook_secret: SecretStr | None = None

    upstash_redis_rest_url: str | None = None
    upstash_redis_rest_token: SecretStr | None = None
    rate_limit_per_minute: int = 12
    rate_limit_per_day: int = 200
    # How many proxies in front of the API append to X-Forwarded-For. 0 trusts no header.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    run_worker: bool = True
    # True on a host that freezes the process between requests: Vercel Functions, which
    # set VERCEL=1, so it switches on by itself there. The background worker does not run;
    # a request that queues CRM work finishes it before its response ends, and the
    # GitHub Actions cron retries whatever failed.
    serverless: bool = Field(default=False, validation_alias=AliasChoices("serverless", "vercel"))
    outbox_max_attempts: int = Field(default=5, ge=1, le=20)
    outbox_base_delay_seconds: float = Field(default=10.0, gt=0)
    outbox_poll_seconds: float = Field(default=5.0, gt=0)
    outbox_lease_seconds: int = 60
    retention_days: int = Field(default=30, ge=1)

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, value: str) -> str:
        return normalize_database_url(value)

    @field_validator("alert_webhook_url")
    @classmethod
    def _known_alert_host(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value():
            return None
        url = value.get_secret_value()
        if not url.startswith("https://") or not any(f"//{h}/" in url for h in ALERT_HOSTS):
            raise ValueError("ALERT_WEBHOOK_URL must be a Slack or Discord https webhook")
        return value

    @model_validator(mode="after")
    def _production_rules(self) -> Settings:
        if self.environment == "production":
            if self.database_url.startswith("sqlite"):
                raise ValueError("Production needs a Postgres DATABASE_URL")
            if "localhost" in self.web_origins:
                raise ValueError("Production WEB_ORIGINS must not include localhost")
        if bool(self.telegram_bot_token) != bool(self.telegram_webhook_secret):
            raise ValueError("Set TELEGRAM_BOT_TOKEN and TELEGRAM_WEBHOOK_SECRET together")
        return self

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.web_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
