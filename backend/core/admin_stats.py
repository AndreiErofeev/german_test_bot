"""Usage numbers for the owner's admin menu."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berlin_time import BERLIN_TZ
from backend.core.models import Attempt, ExamSession, Feedback, User

# Key in `users_by_ui_lang` for users who have not chosen a UI language yet.
NO_UI_LANG = "none"


@dataclass(frozen=True)
class AdminStats:
    users_total: int
    users_onboarded: int
    users_new_7d: int
    users_new_30d: int
    active_today: int
    active_7d: int
    active_30d: int
    practice_today: int
    practice_7d: int
    exams_7d: int
    exams_total: int
    pass_rate: float | None
    users_by_ui_lang: dict[str, int]
    reminders_on: int
    feedback_new: int


async def build_admin_stats(session: AsyncSession, now: datetime) -> AdminStats:
    """Count users, activity, exams, reminders and new feedback as of `now`.

    "Today" is the Europe/Berlin calendar day; 7 and 30 days are rolling windows.
    Active = at least one attempt (practice or exam). Pass rate = passed share of
    all finished exams, None when there are none.
    """
    day_start = now.astimezone(BERLIN_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    d7 = now - timedelta(days=7)
    d30 = now - timedelta(days=30)

    async def count(column, *conditions) -> int:
        return await session.scalar(select(func.count(column)).where(*conditions)) or 0

    async def active(since: datetime) -> int:
        return await count(Attempt.user_id.distinct(), Attempt.answered_at >= since)

    async def practice(since: datetime) -> int:
        return await count(Attempt.id, Attempt.mode == "practice", Attempt.answered_at >= since)

    finished = ExamSession.finished_at.is_not(None)
    exams_total = await count(ExamSession.id, finished)
    exams_passed = await count(ExamSession.id, finished, ExamSession.passed.is_(True))

    lang_rows = await session.execute(
        select(func.coalesce(User.ui_lang, NO_UI_LANG), func.count()).group_by(User.ui_lang)
    )

    return AdminStats(
        users_total=await count(User.id),
        users_onboarded=await count(
            User.id,
            User.ui_lang.is_not(None),
            User.translation_lang.is_not(None),
            User.bundesland.is_not(None),
        ),
        users_new_7d=await count(User.id, User.created_at >= d7),
        users_new_30d=await count(User.id, User.created_at >= d30),
        active_today=await active(day_start),
        active_7d=await active(d7),
        active_30d=await active(d30),
        practice_today=await practice(day_start),
        practice_7d=await practice(d7),
        exams_7d=await count(ExamSession.id, ExamSession.finished_at >= d7),
        exams_total=exams_total,
        pass_rate=exams_passed / exams_total if exams_total else None,
        users_by_ui_lang={lang: n for lang, n in lang_rows.all()},
        reminders_on=await count(User.id, User.reminder_time.is_not(None)),
        feedback_new=await count(Feedback.id, Feedback.status == "new"),
    )
