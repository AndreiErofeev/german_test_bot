"""User-owned question marking: a parallel, user-controlled
bookmark set. Never read by ``backend.core.practice_selection.pick_next_question``
and never written by ``backend.core.srs.record_review`` - marking has no
effect on question selection, and vice versa.

``apply_auto_mark`` is the shared auto-save/auto-unsave behaviour, called
after every practice answer from both ``backend.api.routes.practice.submit_practice_answer``
(Mini App) and ``backend.bot.handlers.practice.handle_answer`` (bot), so the
marked set stays one state regardless of which surface answered - the same
principle as those handlers' shared SRS/Attempt writes.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import QuestionMark, User
from backend.core.srs import load_progress


async def is_marked(session: AsyncSession, user_id: int, question_id: int) -> bool:
    result = await session.scalar(
        select(QuestionMark.id).where(
            QuestionMark.user_id == user_id, QuestionMark.question_id == question_id
        )
    )
    return result is not None


async def mark_question(session: AsyncSession, user_id: int, question_id: int) -> None:
    """Idempotent - marking an already-marked question is not an error. Does
    not commit, same contract as backend.core.srs.record_review.
    """
    if await is_marked(session, user_id, question_id):
        return
    session.add(QuestionMark(user_id=user_id, question_id=question_id))
    await session.flush()


async def unmark_question(session: AsyncSession, user_id: int, question_id: int) -> None:
    """Idempotent - unmarking an already-unmarked question is not an error.
    Does not commit, same contract as mark_question.
    """
    await session.execute(
        delete(QuestionMark).where(
            QuestionMark.user_id == user_id, QuestionMark.question_id == question_id
        )
    )


async def apply_auto_mark(
    session: AsyncSession, user: User, question_id: int, is_correct: bool
) -> None:
    """After a practice answer (the SRS state already updated): save a wrong answer
    when ``user.auto_mark_wrong``; unsave a Learned question when ``user.auto_unmark_learned``.
    """
    if not is_correct:
        if user.auto_mark_wrong:
            await mark_question(session, user.id, question_id)
        return
    if user.auto_unmark_learned:
        progress = await load_progress(session, user.id, question_id)
        if progress.status == "learned":
            await unmark_question(session, user.id, question_id)
