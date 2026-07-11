"""Unit tests for backend.core.feedback: the shared store-then-post service
used by both the bot's `/feedback` and `POST /api/feedback` (issue #12).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from backend.core.feedback import build_bot_context, submit_feedback
from backend.core.models import Attempt, Feedback, Question, User


class _RaisingBot:
    """Minimal stand-in exercising submit_feedback's best-effort posting
    without any real aiogram/Telegram machinery - only `send_message` is
    ever called on it."""

    async def send_message(self, chat_id, text):
        raise RuntimeError("Telegram is down")


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=42, ui_lang="en", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _seed_question(db_session, **overrides) -> Question:
    defaults = dict(
        catalog_number=1,
        scope="general",
        text_de="Q?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


async def test_admin_group_post_failure_does_not_lose_the_feedback_row(db_session):
    """Acceptance criterion: a posting failure must not lose the DB row."""
    user = await _seed_user(db_session)

    feedback = await submit_feedback(
        db_session,
        bot=_RaisingBot(),
        feedback_chat_id=-100123,
        user=user,
        first_name="Maria",
        username=None,
        context=None,
        text="hello",
    )

    assert feedback.id is not None
    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert len(rows) == 1
    assert rows[0].text == "hello"


async def test_build_bot_context_defaults_to_bot_with_no_attempts(db_session):
    user = await _seed_user(db_session)

    context = await build_bot_context(db_session, user.id)

    assert context == "bot"


async def test_build_bot_context_uses_most_recent_attempt(db_session):
    user = await _seed_user(db_session)
    q1 = await _seed_question(db_session, catalog_number=1)
    q2 = await _seed_question(db_session, catalog_number=2)
    now = datetime.now(tz=UTC)

    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=q1.id,
            mode="practice",
            chosen_option=0,
            is_correct=True,
            answered_at=now - timedelta(minutes=5),
        )
    )
    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=q2.id,
            mode="exam",
            chosen_option=0,
            is_correct=True,
            answered_at=now,
        )
    )
    await db_session.commit()

    context = await build_bot_context(db_session, user.id)

    assert context == "question 2 (exam)"
