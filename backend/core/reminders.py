"""Daily reminder core logic (issue #13, design §6).

The opt-in state lives on two plain columns on ``User`` (backend.core.models):
``reminder_time`` (nullable TIME; NULL = opted out - the default) and
``reminder_last_sent_on`` (nullable DATE; NULL = never sent). Both are read
and written only through the helpers here so the Mini App settings screen
(issue #16) can reuse them without duplicating the logic.

Times are interpreted in **Europe/Berlin** (the audience is in Germany), not
UTC: ``/reminder`` stores the wall-clock hour the user picked, and
``due_for_reminder`` compares it against the current Berlin wall-clock time.
The aiogram scheduler loop that actually sends messages lives bot-side
(backend.bot.scheduler) - this module only exposes the field helpers,
eligibility query, and message rendering it needs.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dashboard import build_dashboard
from backend.core.i18n import t
from backend.core.models import User

BERLIN_TZ = ZoneInfo("Europe/Berlin")

# Fixed on-the-hour choices offered by /reminder (controller resolution #4:
# no free-text time parsing).
REMINDER_HOUR_CHOICES: list[int] = [7, 8, 12, 18, 20, 21]


def berlin_now(now: datetime | None = None) -> datetime:
    """`now` (default: real current time) converted to Europe/Berlin.

    Accepts a tz-aware datetime in any timezone (or naive, assumed UTC) so
    callers/tests can inject a fixed clock without worrying about the target
    timezone themselves.
    """
    if now is None:
        now = datetime.now(tz=UTC)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    return now.astimezone(BERLIN_TZ)


async def set_reminder_time(
    session: AsyncSession, user: User, value: time | None, now: datetime | None = None
) -> None:
    """Set (or clear, with `None`) the user's daily reminder time; commits.

    A time already passed today (Berlin) counts today's reminder as sent, so
    the first one comes tomorrow instead of on the next scheduler tick.
    """
    user.reminder_time = value
    now_berlin = berlin_now(now)
    if value is not None and value <= now_berlin.time():
        user.reminder_last_sent_on = now_berlin.date()
    await session.commit()


async def mark_reminder_sent(session: AsyncSession, user: User, sent_on: date) -> None:
    user.reminder_last_sent_on = sent_on
    await session.commit()


def should_offer_reminder(user: User) -> bool:
    """True the first time a practice session ends while the user is opted
    out of reminders and has never been offered the one-tap setup (issue
    #20, UX review F4) - checked at the Stop / no-more-questions moments.
    Declining ("off") or ignoring the offer both leave `reminder_time` NULL,
    but `reminder_offered_at` is stamped as soon as the offer is *sent*
    (mark_reminder_offered), so either way it never re-offers.
    """
    return user.reminder_time is None and user.reminder_offered_at is None


async def mark_reminder_offered(session: AsyncSession, user: User, sent_at: datetime) -> None:
    user.reminder_offered_at = sent_at
    await session.commit()


async def due_for_reminder(session: AsyncSession, now_berlin: datetime) -> list[User]:
    """Users whose reminder is due right now (Berlin wall-clock): opted in,
    their chosen time has been reached, and they haven't already gotten
    today's reminder. Restart-safe by construction - no in-memory schedule,
    everything is read fresh from the DB each call.
    """
    today = now_berlin.date()
    current_time = now_berlin.time()
    result = await session.execute(
        select(User).where(
            User.reminder_time.is_not(None),
            User.reminder_time <= current_time,
            or_(User.reminder_last_sent_on.is_(None), User.reminder_last_sent_on != today),
        )
    )
    return list(result.scalars().all())


async def render_reminder_message(session: AsyncSession, user: User, now: datetime) -> str:
    """Localized daily reminder text: streak + due count (from the same
    backend.core.dashboard.build_dashboard the Mini App dashboard and /stats
    use) + a Start-practice hint.
    """
    dashboard = await build_dashboard(session, user, now)
    return t(user.ui_lang, "reminder_daily").format(
        streak=dashboard.streak_days, due=dashboard.due_count
    )
