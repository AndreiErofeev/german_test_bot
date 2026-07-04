import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.api.routes.health import router as health_router
from backend.api.routes.webhook import router as webhook_router
from backend.bot.setup import build_bot, build_dispatcher
from backend.core.config import get_settings

logger = logging.getLogger("backend.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.bot = None
    app.state.dispatcher = build_dispatcher()
    polling_task: asyncio.Task | None = None

    if not settings.bot_token:
        logger.warning("BOT_TOKEN not set; running API-only (Telegram polling skipped).")
    else:
        bot = build_bot(settings.bot_token)
        if bot is None:
            logger.warning("BOT_TOKEN is invalid; running API-only (Telegram polling skipped).")
        else:
            app.state.bot = bot
            if settings.env == "dev":
                polling_task = asyncio.create_task(app.state.dispatcher.start_polling(bot))
                logger.info("Started Telegram long-polling (dev mode).")

    try:
        yield
    finally:
        if polling_task:
            polling_task.cancel()
            try:
                await polling_task
            except asyncio.CancelledError:
                pass
        if app.state.bot:
            await app.state.bot.session.close()


def create_app() -> FastAPI:
    app = FastAPI(title="Einbuergerungstest Trainer", lifespan=lifespan)
    app.include_router(health_router)
    app.include_router(webhook_router)
    return app


app = create_app()
