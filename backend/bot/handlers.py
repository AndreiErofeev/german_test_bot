"""aiogram handlers. Shared by both long-polling (dev) and webhook (prod).

`create_router()` is a factory (not a module-level Router singleton) because
aiogram forbids attaching one Router to more than one Dispatcher — a
singleton would make every Dispatcher after the first (tests, app factory
reuse) blow up with "Router is already attached".
"""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

GREETING = (
    "Willkommen! I'm your Einbürgerungstest practice bot.\n\n"
    "This is an early build — practice questions are on the way. "
    "For now, just know that /start works."
)


async def handle_start(message: Message) -> None:
    await message.answer(GREETING)


def create_router() -> Router:
    router = Router(name="core")
    router.message.register(handle_start, CommandStart())
    return router
