"""Application settings, loaded from environment variables / .env."""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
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

    # Bot API server base URL, e.g. http://127.0.0.1:8090 for the local
    # Telegram emulator (scripts/tg_emulator). Empty = the real Telegram API.
    bot_api_base: str = ""

    # Shared secret Telegram sends back in the `X-Telegram-Bot-Api-Secret-Token`
    # header on webhook calls (checked by the webhook route in prod).
    webhook_secret: str = "dev-secret"

    # Public HTTPS URL Telegram posts updates to in prod (issue #2), e.g.
    # https://example.com:8443/tg/webhook. Empty = register no webhook.
    webhook_url: str = ""

    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/german_test_bot"

    # Sponsor line on exam result cards (issue #9); off in v1.
    ads_enabled: bool = False

    # Public URL of the deployed Mini App (issue #10), e.g. https://example.com.
    # Empty = skip setting the bot's chat menu button (Mini App not deployed yet).
    webapp_url: str = ""

    # Private admin group chat id for live-posting feedback submissions
    # (issue #12, design §5): create the group, add the bot, use its chat id.
    # None/unset = skip posting; the feedback row is still stored either way.
    # Also the only chat where support replies and /reply work (unset = off).
    feedback_chat_id: int | None = None

    @field_validator("feedback_chat_id", mode="before")
    @classmethod
    def _empty_feedback_chat_id_as_none(cls, value: object) -> object:
        """An empty-string env value (the shipped .env.example default) must
        not fail int parsing; treat it the same as unset."""
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("feedback_chat_id")
    @classmethod
    def _feedback_chat_id_is_a_group(cls, value: int | None) -> int | None:
        """Group ids are negative. A positive id is a private chat, where the
        admin-group handlers would take over that person's own messages."""
        if value is not None and value >= 0:
            raise ValueError("FEEDBACK_CHAT_ID must be a group id (negative, e.g. -100...)")
        return value

    # Telegram user id of the owner, who may use /admin. None/unset = the
    # admin menu is off for everyone.
    admin_user_id: int | None = None

    @field_validator("admin_user_id", mode="before")
    @classmethod
    def _empty_admin_user_id_as_none(cls, value: object) -> object:
        """An empty-string env value (the shipped .env.example default) means off."""
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @model_validator(mode="after")
    def _no_shipped_webhook_secret_in_prod(self) -> "Settings":
        """Anyone who knows the shipped secret could post forged updates to
        the prod webhook, so prod refuses to start with it (issue #2)."""
        if self.env == "prod" and self.webhook_secret == "dev-secret":
            raise ValueError("WEBHOOK_SECRET must be set to a random value when ENV=prod")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
