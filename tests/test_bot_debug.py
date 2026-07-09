"""`/timetravel N` debug command (issue #7): ages the caller's own srs_state
rows by N days so due-review behavior is demoable without waiting days.
"""

from datetime import UTC, datetime, timedelta

from aiogram.methods import SendMessage

from backend.bot.setup import build_dispatcher
from backend.core.models import Question, SrsState, User
from tests.telegram_fakes import make_bot, message_update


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


async def _seed_user(db_session, tg_user_id: int) -> User:
    user = User(tg_user_id=tg_user_id)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _seed_srs_state(db_session, user, question, due_at, last_reviewed_at=None) -> SrsState:
    state = SrsState(
        user_id=user.id,
        question_id=question.id,
        ease=2.5,
        interval_days=10,
        reps=2,
        due_at=due_at,
        last_reviewed_at=last_reviewed_at,
    )
    db_session.add(state)
    await db_session.commit()
    await db_session.refresh(state)
    return state


async def test_timetravel_ages_due_at_and_last_reviewed_at_by_n_days(db_session, db_sessionmaker):
    base = datetime.now(tz=UTC)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, tg_user_id=42)
    state = await _seed_srs_state(
        db_session, user, question, due_at=base + timedelta(days=10), last_reviewed_at=base
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/timetravel 15"))

    await db_session.refresh(state)
    assert state.due_at == base + timedelta(days=10) - timedelta(days=15)
    assert state.last_reviewed_at == base - timedelta(days=15)

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert "15" in sent[0].text
    assert "due now: 1" in sent[0].text
    await bot.session.close()


async def test_timetravel_defaults_to_one_day_when_no_argument(db_session, db_sessionmaker):
    base = datetime.now(tz=UTC)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, tg_user_id=42)
    state = await _seed_srs_state(db_session, user, question, due_at=base + timedelta(hours=2))
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/timetravel"))

    await db_session.refresh(state)
    assert state.due_at == base + timedelta(hours=2) - timedelta(days=1)
    await bot.session.close()


async def test_timetravel_only_touches_the_callers_own_rows(db_session, db_sessionmaker):
    base = datetime.now(tz=UTC)
    question = await _seed_question(db_session)
    caller = await _seed_user(db_session, tg_user_id=42)
    other = await _seed_user(db_session, tg_user_id=99)
    other_state = await _seed_srs_state(
        db_session, other, question, due_at=base + timedelta(days=5)
    )
    await _seed_srs_state(db_session, caller, question, due_at=base + timedelta(days=5))
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/timetravel 3"))

    await db_session.refresh(other_state)
    assert other_state.due_at == base + timedelta(days=5)  # untouched
    await bot.session.close()


async def test_timetravel_replies_due_now_zero_when_caller_has_no_rows(db_session, db_sessionmaker):
    await _seed_user(db_session, tg_user_id=42)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/timetravel 1"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert "due now: 0" in sent[0].text
    await bot.session.close()
