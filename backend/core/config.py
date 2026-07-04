"""Application settings, loaded from environment variables / .env."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Literal["dev", "prod"] = "dev"

    # Telegram Bot API token. None/empty means "API-only mode" — no polling,
    # no webhook processing, just the REST surface (used e.g. for local
    # backend work with no bot configured yet).
    bot_token: str | None = None

    # Shared secret Telegram sends back in the `X-Telegram-Bot-Api-Secret-Token`
    # header on webhook calls (checked by the webhook route in prod).
    webhook_secret: str = "dev-secret"

    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/german_test_bot"


@lru_cache
def get_settings() -> Settings:
    return Settings()
