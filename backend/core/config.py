"""Application settings, loaded from environment variables / .env."""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Literal["dev", "prod"] = "dev"

    # Telegram Bot API token. None/empty means "API-only mode" — no polling,
    # no webhook processing, just the REST surface (used e.g. for local
    # backend work with no bot configured yet).
    bot_token: str | None = None

    @field_validator("bot_token", mode="before")
    @classmethod
    def _ignore_placeholder_token(cls, value: object) -> str | None:
        """Treat empty and .env.example-placeholder tokens as "no token".

        The shipped placeholder ("123456:PLACEHOLDER-BOT-TOKEN") is
        syntactically valid to aiogram's validate_token(), so without this
        the app would start polling against a token that can never work.
        Normalizing here keeps the graceful API-only path honest for the
        exact default we ship.
        """
        if value is None:
            return None
        token = str(value).strip()
        if not token or "PLACEHOLDER" in token.upper():
            return None
        return token

    # Shared secret Telegram sends back in the `X-Telegram-Bot-Api-Secret-Token`
    # header on webhook calls (checked by the webhook route in prod).
    webhook_secret: str = "dev-secret"

    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/german_test_bot"

    # Sponsor line on exam result cards (issue #9); off in v1.
    ads_enabled: bool = False

    # Public URL of the deployed Mini App (issue #10), e.g. https://example.com.
    # Empty = skip setting the bot's chat menu button (Mini App not deployed yet).
    webapp_url: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
