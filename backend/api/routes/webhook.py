"""Webhook route for prod. Long-polling is used in dev instead (see api/main.py).

Wiring only: real webhook registration (calling setWebhook with the public
Lightsail/Caddy URL) is infra work for a later issue.
"""

from aiogram.types import Update
from fastapi import APIRouter, Header, HTTPException, Request

from backend.core.config import get_settings

router = APIRouter()


@router.post("/tg/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
):
    settings = get_settings()
    if x_telegram_bot_api_secret_token != settings.webhook_secret:
        raise HTTPException(status_code=401, detail="invalid secret token")

    bot = request.app.state.bot
    dispatcher = request.app.state.dispatcher
    if bot is None or dispatcher is None:
        raise HTTPException(status_code=503, detail="bot not configured")

    update = Update.model_validate(await request.json())
    await dispatcher.feed_webhook_update(bot, update)
    return {"ok": True}
