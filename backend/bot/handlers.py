"""aiogram handlers. Shared by both long-polling (dev) and webhook (prod)."""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

router = Router(name="core")

GREETING = (
    "Willkommen! I'm your Einbürgerungstest practice bot.\n\n"
    "This is an early build — practice questions are on the way. "
    "For now, just know that /start works."
)


@router.message(CommandStart())
async def handle_start(message: Message) -> None:
    await message.answer(GREETING)
