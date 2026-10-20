"""aiogram handlers, split by concern once the single-file module outgrew
~300 lines. `create_router()` stays the one public entry point — shared by
both long-polling (dev) and webhook (prod), and by tests.
"""

from aiogram import Router

from backend.bot.handlers.admin import register_admin_handlers
from backend.bot.handlers.admin_ads import register_admin_ads_handlers
from backend.bot.handlers.debug import register_debug_handlers
from backend.bot.handlers.delete_me import register_delete_me_handlers
from backend.bot.handlers.exam import register_exam_handlers
from backend.bot.handlers.feedback import register_feedback_handlers
from backend.bot.handlers.help import register_help_handlers
from backend.bot.handlers.onboarding import register_onboarding_handlers
from backend.bot.handlers.practice import register_practice_handlers
from backend.bot.handlers.reminders import register_reminder_handlers
from backend.bot.handlers.settings import register_settings_handlers
from backend.bot.handlers.stats import register_stats_handlers
from backend.bot.handlers.support import register_support_handlers


def create_router() -> Router:
    router = Router(name="core")
    # First: only acts on the admin's pending ad input step, and passes
    # commands on to their own handlers.
    register_admin_ads_handlers(router)
    # Next, so admin-group messages never reach the user handlers.
    register_support_handlers(router)
    register_onboarding_handlers(router)
    register_practice_handlers(router)
    register_exam_handlers(router)
    register_debug_handlers(router)
    register_admin_handlers(router)
    register_settings_handlers(router)
    register_feedback_handlers(router)
    register_stats_handlers(router)
    register_delete_me_handlers(router)
    register_reminder_handlers(router)
    register_help_handlers(router)
    return router
