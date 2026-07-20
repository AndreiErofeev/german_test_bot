"""User-owned question marking (issue #32): a parallel, user-controlled
bookmark set. Never read by ``backend.core.practice_selection.pick_next_question``
and never written by ``backend.core.srs.record_review`` - marking has no
effect on question selection, and vice versa.

``apply_auto_mark`` is the shared auto-mark/auto-unmark behaviour, called
after every practice answer from both ``backend.api.routes.practice.submit_practice_answer``
(Mini App) and ``backend.bot.handlers.practice.handle_answer`` (bot), so the
marked set stays one state regardless of which surface answered - the same
principle as those handlers' shared SRS/Attempt writes.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import QuestionMark, User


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
    """After a practice answer: mark on wrong when ``user.auto_mark_wrong``,
    unmark on correct when ``user.auto_unmark_correct``. A separate concern
    from ``backend.core.srs.record_review`` - not entangled with it.
    """
    if is_correct:
        if user.auto_unmark_correct:
            await unmark_question(session, user.id, question_id)
    elif user.auto_mark_wrong:
        await mark_question(session, user.id, question_id)
