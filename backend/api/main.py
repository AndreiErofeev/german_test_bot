import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.api.routes.browse import router as browse_router
from backend.api.routes.dashboard import router as dashboard_router
from backend.api.routes.exam import router as exam_router
from backend.api.routes.feedback import router as feedback_router
from backend.api.routes.health import router as health_router
from backend.api.routes.marks import router as marks_router
from backend.api.routes.practice import router as practice_router
from backend.api.routes.questions import router as questions_router
from backend.api.routes.settings import router as settings_router
from backend.api.routes.webhook import router as webhook_router
from backend.bot.scheduler import run_reminder_scheduler
from backend.bot.setup import build_bot, build_dispatcher, set_bot_commands, set_webapp_menu_button
from backend.core.config import get_settings
from backend.core.content import CONTENT_DIR
from backend.core.db import AsyncSessionLocal

logger = logging.getLogger("backend.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.bot = None
    app.state.dispatcher = build_dispatcher()
    app.state.reminder_task = None
    polling_task: asyncio.Task | None = None

    if not settings.bot_token:
        logger.warning("BOT_TOKEN not set; running API-only (Telegram polling skipped).")
    else:
        bot = build_bot(settings.bot_token)
        if bot is None:
            logger.warning("BOT_TOKEN is invalid; running API-only (Telegram polling skipped).")
        else:
            app.state.bot = bot
            try:
                await set_bot_commands(bot)
            except Exception:
                logger.exception("Failed to set bot command menu.")
            # Reminders (issue #13) must fire in production too, not just
            # dev long-polling, so this starts whenever the bot itself does
            # - independent of the dev-only polling branch below.
            app.state.reminder_task = asyncio.create_task(
                run_reminder_scheduler(bot, AsyncSessionLocal)
            )
            if settings.webapp_url:
                try:
                    await set_webapp_menu_button(bot, settings.webapp_url)
                except Exception:
                    logger.exception("Failed to set Mini App menu button.")
            if settings.env == "dev":
                # handle_signals=False: uvicorn owns SIGINT/SIGTERM in this
                # one-process setup; aiogram's default (True) would replace
                # uvicorn's handlers and break Ctrl-C / docker compose down.
                polling_task = asyncio.create_task(
                    app.state.dispatcher.start_polling(bot, handle_signals=False)
                )
                logger.info("Started Telegram long-polling (dev mode).")

    try:
        yield
    finally:
        if polling_task:
            # If polling already died (e.g. Telegram rejected the token),
            # cancel() is a no-op on the finished task and awaiting it would
            # re-raise its stored exception — log it instead of letting it
            # escape and fail application shutdown.
            polling_task.cancel()
            try:
                await polling_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("Telegram polling task failed.")
        if app.state.reminder_task:
            app.state.reminder_task.cancel()
            try:
                await app.state.reminder_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("Reminder scheduler task failed.")
        if app.state.bot:
            await app.state.bot.session.close()


def create_app() -> FastAPI:
    app = FastAPI(title="Einbuergerungstest Trainer", lifespan=lifespan)
    app.include_router(health_router)
    app.include_router(webhook_router)
    # browse_router (issue #33) must be registered before questions_router:
    # both define paths under /api/questions, and questions_router's
    # /questions/{question_id} has no int converter in the path pattern, so
    # if it were tried first "/questions/browse" would match it (then 422 on
    # int-casting "browse") instead of falling through to this route.
    app.include_router(browse_router)
    app.include_router(questions_router)
    app.include_router(dashboard_router)
    app.include_router(practice_router)
    app.include_router(marks_router)
    app.include_router(exam_router)
    app.include_router(feedback_router)
    app.include_router(settings_router)
    # Question images served over HTTP (issue #11) - the bot itself still
    # sends them from disk via FSInputFile; this is the Mini App's path.
    app.mount("/images", StaticFiles(directory=CONTENT_DIR / "images"), name="images")
    return app


app = create_app()
