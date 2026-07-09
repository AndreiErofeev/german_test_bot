"""Language resolution + DB fetch for pre-generated explanations (issue #8).

Issue 4b populated one (why, hint) pair per (question, lang) in the
`explanations` table at content-generation time; this module only reads that
table — no LLM call here or in any caller.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Explanation, User

# Real translation languages (mirrors backend.bot.handlers.practice); "none"/
# None mean the user declined one at onboarding.
REAL_EXPLANATION_LANGS = {"en", "ru", "tr"}


def explanation_lang(user: User) -> str:
    """Resolve the language to serve a user's explanation in: their chosen
    translation language if it's a real one, else their UI language, else
    German. All four languages exist for every question, so this always
    resolves to a row that exists.
    """
    if user.translation_lang in REAL_EXPLANATION_LANGS:
        return user.translation_lang
    return user.ui_lang or "de"


async def get_explanation(session: AsyncSession, question_id: int, lang: str) -> Explanation | None:
    return await session.scalar(
        select(Explanation).where(
            Explanation.question_id == question_id,
            Explanation.lang == lang,
        )
    )
