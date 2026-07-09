"""Practice-question selection (issue #5).

Deterministic, no ease factors: prefer a question the user hasn't answered
yet; otherwise serve their least-recently-answered one. Issue #7 replaces
this function's body with real SM-2-lite spaced repetition without touching
any bot handler — they only ever call ``pick_next_question``.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Attempt, Question


async def pick_next_question(
    session: AsyncSession, user_id: int, bundesland: str | None
) -> Question | None:
    """Return the next practice question from the user's pool.

    Pool = the 300 general questions + the user's chosen Bundesland's 10 (or
    just the 300 if no Bundesland is set yet, which shouldn't happen post
    onboarding but is handled defensively).
    """
    scopes = ["general"]
    if bundesland:
        scopes.append(bundesland)

    answered_question_ids = select(Attempt.question_id).where(Attempt.user_id == user_id)

    unseen_stmt = (
        select(Question)
        .where(Question.scope.in_(scopes))
        .where(Question.id.not_in(answered_question_ids))
        .order_by(Question.scope, Question.catalog_number)
        .limit(1)
    )
    question = (await session.execute(unseen_stmt)).scalar_one_or_none()
    if question is not None:
        return question

    least_recently_answered_stmt = (
        select(Question)
        .join(Attempt, Attempt.question_id == Question.id)
        .where(Attempt.user_id == user_id, Question.scope.in_(scopes))
        .order_by(Attempt.answered_at.asc(), Question.id.asc())
        .limit(1)
    )
    return (await session.execute(least_recently_answered_stmt)).scalar_one_or_none()
