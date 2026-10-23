"""backend.core.marks (issue #32): the user-owned QuestionMark set.

Parallel to backend.core.srs - mark_question/unmark_question are simple,
idempotent writes with no SM-2 math, and apply_auto_mark is the shared
auto-mark/auto-unmark behaviour called from both practice answer paths (see
tests/test_practice_api.py and tests/test_bot_practice.py for the API/bot
wiring; this file exercises the core module directly).
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select

from backend.core.marks import apply_auto_mark, is_marked, mark_question, unmark_question
from backend.core.models import Question, QuestionMark, SrsState, User
from backend.core.question_status import LEARNED_STREAK


async def _seed_question(db_session, **overrides) -> Question:
    defaults = dict(
        catalog_number=1,
        scope="general",
        text_de="Frage?",
        options=["a", "b", "c", "d"],
        correct_index=0,
        topic=None,
        image_path=None,
        image_credit=None,
        catalog_version="2025-05-07",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=1)
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# --- mark_question / unmark_question / is_marked ------------------------------


async def test_mark_question_creates_a_row(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)

    await mark_question(db_session, user.id, question.id)
    await db_session.commit()

    assert await is_marked(db_session, user.id, question.id) is True


async def test_mark_question_is_idempotent(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)

    await mark_question(db_session, user.id, question.id)
    await mark_question(db_session, user.id, question.id)
    await db_session.commit()

    rows = (
        (await db_session.execute(select(QuestionMark).where(QuestionMark.user_id == user.id)))
        .scalars()
        .all()
    )
    assert len(rows) == 1


async def test_unmark_question_removes_the_row(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)
    await mark_question(db_session, user.id, question.id)
    await db_session.commit()

    await unmark_question(db_session, user.id, question.id)
    await db_session.commit()

    assert await is_marked(db_session, user.id, question.id) is False


async def test_unmark_question_on_an_unmarked_question_is_not_an_error(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)

    await unmark_question(db_session, user.id, question.id)
    await db_session.commit()

    assert await is_marked(db_session, user.id, question.id) is False


async def test_mark_question_does_not_commit(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)
    user_id, question_id = user.id, question.id

    await mark_question(db_session, user_id, question_id)
    await db_session.rollback()

    assert await is_marked(db_session, user_id, question_id) is False


async def test_marks_are_scoped_per_user(db_session):
    user_a = await _seed_user(db_session, tg_user_id=1)
    user_b = await _seed_user(db_session, tg_user_id=2)
    question = await _seed_question(db_session)

    await mark_question(db_session, user_a.id, question.id)
    await db_session.commit()

    assert await is_marked(db_session, user_a.id, question.id) is True
    assert await is_marked(db_session, user_b.id, question.id) is False


# --- apply_auto_mark -----------------------------------------------------------


async def test_apply_auto_mark_marks_on_wrong_answer_when_auto_mark_wrong_is_on(db_session):
    user = await _seed_user(db_session, auto_mark_wrong=True)
    question = await _seed_question(db_session)

    await apply_auto_mark(db_session, user, question.id, is_correct=False)
    await db_session.commit()

    assert await is_marked(db_session, user.id, question.id) is True


async def test_apply_auto_mark_does_not_mark_on_wrong_answer_when_auto_mark_wrong_is_off(
    db_session,
):
    user = await _seed_user(db_session, auto_mark_wrong=False)
    question = await _seed_question(db_session)

    await apply_auto_mark(db_session, user, question.id, is_correct=False)
    await db_session.commit()

    assert await is_marked(db_session, user.id, question.id) is False


async def _seed_streak(db_session, user, question, reps: int) -> None:
    db_session.add(
        SrsState(user_id=user.id, question_id=question.id, reps=reps, due_at=datetime.now(tz=UTC))
    )
    await db_session.commit()


async def test_apply_auto_mark_unmarks_a_learned_question_when_auto_unmark_learned_is_on(
    db_session,
):
    user = await _seed_user(db_session, auto_unmark_learned=True)
    question = await _seed_question(db_session)
    await _seed_streak(db_session, user, question, reps=LEARNED_STREAK)
    await mark_question(db_session, user.id, question.id)
    await db_session.commit()

    await apply_auto_mark(db_session, user, question.id, is_correct=True)
    await db_session.commit()

    assert await is_marked(db_session, user.id, question.id) is False


async def test_apply_auto_mark_keeps_a_learned_question_when_auto_unmark_learned_is_off(
    db_session,
):
    user = await _seed_user(db_session, auto_unmark_learned=False)
    question = await _seed_question(db_session)
    await _seed_streak(db_session, user, question, reps=LEARNED_STREAK)
    await mark_question(db_session, user.id, question.id)
    await db_session.commit()

    await apply_auto_mark(db_session, user, question.id, is_correct=True)
    await db_session.commit()

    assert await is_marked(db_session, user.id, question.id) is True


async def test_apply_auto_mark_keeps_a_correctly_answered_question_that_is_not_learned_yet(
    db_session,
):
    user = await _seed_user(db_session, auto_unmark_learned=True)
    question = await _seed_question(db_session)
    await _seed_streak(db_session, user, question, reps=LEARNED_STREAK - 1)
    await mark_question(db_session, user.id, question.id)
    await db_session.commit()

    await apply_auto_mark(db_session, user, question.id, is_correct=True)
    await db_session.commit()

    assert await is_marked(db_session, user.id, question.id) is True
