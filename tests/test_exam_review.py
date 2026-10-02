"""Exam review mode (issue #22): step through missed questions with
explanations after a finished exam.

Covers the shared core derivation (`backend.core.exam.get_missed_review_questions`)
and the bot's paginated review flow. The API route (`GET /api/exam/review`) is
covered in `tests/test_exam_api.py`, alongside the rest of `/api/exam/*`.
"""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageReplyMarkup,
    SendMessage,
    SendPhoto,
)

from backend.bot.setup import build_dispatcher
from backend.core.exam import (
    EXAM_GENERAL_COUNT,
    EXAM_QUESTION_COUNT,
    EXAM_STATE_COUNT,
    get_missed_review_questions,
)
from backend.core.i18n import t
from backend.core.models import ExamSession, Explanation, Question, User
from tests.telegram_fakes import callback_update, make_bot


async def _seed_questions(db_session, scope: str, count: int, start: int = 1) -> list[Question]:
    questions = []
    for i in range(start, start + count):
        q = Question(
            catalog_number=i,
            scope=scope,
            text_de=f"Frage {scope} {i}?",
            options=["A", "B", "C", "D"],
            correct_index=0,
            topic=None,
            image_path=None,
            image_credit=None,
            catalog_version="test",
        )
        db_session.add(q)
        questions.append(q)
    await db_session.commit()
    for q in questions:
        await db_session.refresh(q)
    return questions


async def _seed_pool(db_session, bundesland: str = "BY") -> list[Question]:
    general = await _seed_questions(db_session, "general", EXAM_GENERAL_COUNT)
    state = await _seed_questions(db_session, bundesland, EXAM_STATE_COUNT)
    return general + state


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=42, ui_lang="de", translation_lang="none", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _make_finished_exam_session(
    db_session, user: User, question_ids: list[int], answers: dict, score: int, passed: bool
) -> ExamSession:
    exam_session = ExamSession(
        user_id=user.id,
        bundesland=user.bundesland,
        question_ids=question_ids,
        answers=answers,
        started_at=datetime.now(tz=UTC),
        finished_at=datetime.now(tz=UTC),
        score=score,
        passed=passed,
    )
    db_session.add(exam_session)
    await db_session.commit()
    await db_session.refresh(exam_session)
    return exam_session


async def _make_active_exam_session(
    db_session, user: User, question_ids: list[int], answers: dict
) -> ExamSession:
    exam_session = ExamSession(
        user_id=user.id,
        bundesland=user.bundesland,
        question_ids=question_ids,
        answers=answers,
        started_at=datetime.now(tz=UTC),
    )
    db_session.add(exam_session)
    await db_session.commit()
    await db_session.refresh(exam_session)
    return exam_session


async def _seed_explanation(db_session, question: Question, **overrides) -> Explanation:
    defaults = dict(question_id=question.id, lang="de", why="Weil...", hint="Merk dir...")
    defaults.update(overrides)
    explanation = Explanation(**defaults)
    db_session.add(explanation)
    await db_session.commit()
    await db_session.refresh(explanation)
    return explanation


# --- core: get_missed_review_questions ----------------------------------------


async def test_missed_review_excludes_correct_includes_wrong_and_unanswered(db_session):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    # index 0: correct; index 1: wrong; index 2: unanswered
    answers = {"0": 0, "1": 1}
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=1, passed=False
    )

    missed = await get_missed_review_questions(db_session, exam_session)

    missed_ids = [m.question.id for m in missed]
    assert questions[0].id not in missed_ids
    assert questions[1].id in missed_ids
    assert questions[2].id in missed_ids


async def test_missed_review_chosen_index_is_none_for_unanswered(db_session):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    answers = {"0": 1}  # index 0 wrong, index 1+ unanswered
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=0, passed=False
    )

    missed = await get_missed_review_questions(db_session, exam_session)

    by_id = {m.question.id: m for m in missed}
    assert by_id[questions[0].id].chosen_index == 1
    assert by_id[questions[1].id].chosen_index is None


async def test_missed_review_is_uncapped_unlike_finalize_exams_weak_area_summary(db_session):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )

    missed = await get_missed_review_questions(db_session, exam_session)

    assert len(missed) == EXAM_QUESTION_COUNT  # all 33 unanswered, none dropped by a cap


async def test_missed_review_preserves_exam_question_order(db_session):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    answers = {}  # all unanswered -> all missed, in question_ids order
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=0, passed=False
    )

    missed = await get_missed_review_questions(db_session, exam_session)

    assert [m.question.id for m in missed] == question_ids


# --- bot: result card review button --------------------------------------------


async def test_result_card_has_review_button_when_there_are_missed_questions(
    db_session, db_sessionmaker
):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    # 0..31 already answered correctly; only the last question is left
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_active_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}:1",  # wrong (correct=0)
            text="...",
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    buttons = [b for row in sent[0].reply_markup.inline_keyboard for b in row]
    review_buttons = [b for b in buttons if b.callback_data == f"examrev:{exam_session.id}:0"]
    assert len(review_buttons) == 1
    assert review_buttons[0].text == t("de", "exam_review_button")
    await bot.session.close()


async def test_result_card_has_no_review_button_on_a_perfect_score(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_active_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}:0",  # correct -> full marks
            text="...",
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    buttons = [b for row in sent[0].reply_markup.inline_keyboard for b in row]
    assert all("examrev:" not in (b.callback_data or "") for b in buttons)
    await bot.session.close()


async def test_result_card_review_button_is_localized_in_russian(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, ui_lang="ru")
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_active_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}:1",
            text="...",
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    buttons = [b for row in sent[0].reply_markup.inline_keyboard for b in row]
    review_button = next(b for b in buttons if "examrev:" in (b.callback_data or ""))
    assert review_button.text == t("ru", "exam_review_button")
    await bot.session.close()


# --- bot: review pagination -----------------------------------------------------


async def test_tapping_review_button_sends_first_missed_question_with_reveal_and_explanation(
    db_session, db_sessionmaker
):
    questions = await _seed_pool(db_session)
    await _seed_explanation(db_session, questions[0], why="Warum-Text", hint="Hinweis-Text")
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    # index 0 wrong (chose 1, correct is 0); rest correct
    answers = {"0": 1, **{str(i): 0 for i in range(1, EXAM_QUESTION_COUNT)}}
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=32, passed=True
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"examrev:{exam_session.id}:0",
            text="...",
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    text = sent[0].text
    assert t("de", "exam_review_progress").format(index=1, total=1) in text
    assert "Frage general 1?" in text
    assert "1. A ✅" in text
    assert "2. B ❌" in text
    assert "💡 Warum-Text" in text
    assert "🧠 Hinweis-Text" in text
    # the tapped message's markup was edited (test-and-set); with no other
    # buttons on it (this callback carries no markup snapshot), removing the
    # review button leaves an empty keyboard
    clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert len(clears) == 1
    assert clears[0].reply_markup.inline_keyboard == []
    await bot.session.close()


async def test_review_last_page_has_no_weiter_button_and_ends_with_encouragement(
    db_session, db_sessionmaker
):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )  # all 33 unanswered: every one is reviewable in the bot (QA 2026-10-02 #8)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"examrev:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}",  # last of 33 pages
            text="...",
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].reply_markup is None
    assert t("de", "exam_review_done") in sent[0].text
    await bot.session.close()


async def test_review_weiter_button_advances_to_the_next_page(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"examrev:{exam_session.id}:0", text="..."
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    weiter_button = sent[0].reply_markup.inline_keyboard[0][0]
    assert weiter_button.callback_data == f"examrev:{exam_session.id}:1"
    assert weiter_button.text == t("de", "next")
    await bot.session.close()


async def test_review_reaches_mistakes_past_the_fifteenth(db_session, db_sessionmaker):
    # QA 2026-10-02 #8: the bot review stopped at 15, hiding the rest.
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"examrev:{exam_session.id}:15", text="..."
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert t("de", "exam_review_progress").format(index=16, total=33) in sent[0].text
    assert sent[0].reply_markup.inline_keyboard[0][0].callback_data == (
        f"examrev:{exam_session.id}:16"
    )
    await bot.session.close()


async def test_review_unanswered_question_shows_no_wrong_marker(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(1, EXAM_QUESTION_COUNT)}  # only index 0 unanswered
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=32, passed=True
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"examrev:{exam_session.id}:0", text="..."
        ),
    )

    text = [c for c in bot.session.calls if isinstance(c, SendMessage)][0].text
    assert "✅" in text
    assert "❌" not in text
    await bot.session.close()


async def test_review_missing_explanation_omits_explanation_lines(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)  # no Explanation rows seeded
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"examrev:{exam_session.id}:0", text="..."
        ),
    )

    text = [c for c in bot.session.calls if isinstance(c, SendMessage)][0].text
    assert "💡" not in text
    assert "🧠" not in text
    await bot.session.close()


async def test_review_serves_explanation_in_users_translation_language(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)
    await _seed_explanation(db_session, questions[0], lang="ru", why="Причина", hint="Подсказка")
    user = await _seed_user(db_session, translation_lang="ru")
    question_ids = [q.id for q in questions]
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"examrev:{exam_session.id}:0", text="..."
        ),
    )

    text = [c for c in bot.session.calls if isinstance(c, SendMessage)][0].text
    assert "Причина" in text
    assert "Подсказка" in text
    await bot.session.close()


async def test_duplicate_review_tap_sends_only_one_page(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    # The result card's real keyboard: Share (url) + Dashboard (web_app) +
    # the review button in one row. Tapping review must remove ONLY the
    # review button - Share/Dashboard survive, no dead-end (review finding).
    result_card_markup = {
        "inline_keyboard": [
            [
                {"text": "📤 Teilen", "url": "https://t.me/share/url?url=x&text=y"},
                {
                    "text": "📊 Dashboard öffnen",
                    "web_app": {"url": "https://example.com/miniapp"},
                },
                {"text": "🔍 Fehler ansehen", "callback_data": f"examrev:{exam_session.id}:0"},
            ]
        ]
    }
    tap = dict(
        chat_id=42,
        message_id=10,
        data=f"examrev:{exam_session.id}:0",
        text="...",
        reply_markup=result_card_markup,
    )

    await dp.feed_update(bot, callback_update(update_id=1, **tap))
    await dp.feed_update(bot, callback_update(update_id=2, **tap))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2  # both taps still get their spinner cleared

    # The edit kept Share/Dashboard and dropped only the review button; the
    # duplicate tap recomputed the same reduced markup and was rejected as
    # not-modified - that rejection IS the try_edit test-and-set.
    edits = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    kept = [b for row in edits[0].reply_markup.inline_keyboard for b in row]
    assert [b.text for b in kept] == ["📤 Teilen", "📊 Dashboard öffnen"]
    assert all(not (b.callback_data or "").startswith("examrev:") for b in kept)
    await bot.session.close()


async def test_review_from_a_non_owner_is_a_no_op(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)
    owner = await _seed_user(db_session, tg_user_id=42)
    await _seed_user(db_session, tg_user_id=99)
    question_ids = [q.id for q in questions]
    exam_session = await _make_finished_exam_session(
        db_session, owner, question_ids, {}, score=0, passed=False
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=99,  # attacker's own chat/user id
            message_id=10,
            data=f"examrev:{exam_session.id}:0",
            text="...",
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent == []
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 1  # still acked so the attacker's spinner clears
    await bot.session.close()


async def test_review_on_an_unfinished_session_is_a_no_op(db_session, db_sessionmaker):
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in questions]
    exam_session = ExamSession(
        user_id=user.id,
        bundesland=user.bundesland,
        question_ids=question_ids,
        answers={},
        started_at=datetime.now(tz=UTC),
    )  # finished_at is None - nothing to review yet
    db_session.add(exam_session)
    await db_session.commit()
    await db_session.refresh(exam_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"examrev:{exam_session.id}:0", text="..."
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent == []
    await bot.session.close()


async def test_review_renders_an_image_question_as_a_photo(db_session, db_sessionmaker):
    placeholder = Question(
        catalog_number=1,
        scope="general",
        text_de="Welche Zahl zeigt den Bundesadler?",
        options=["1", "2", "3", "4"],
        correct_index=2,
        topic=None,
        image_path="images/general_021.png",
        image_credit=None,
        catalog_version="test",
    )
    db_session.add(placeholder)
    await db_session.commit()
    await db_session.refresh(placeholder)
    rest = await _seed_questions(db_session, "general", EXAM_QUESTION_COUNT - 1, start=2)
    user = await _seed_user(db_session)
    question_ids = [placeholder.id] + [q.id for q in rest]
    exam_session = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"examrev:{exam_session.id}:0", text="..."
        ),
    )

    photos = [c for c in bot.session.calls if isinstance(c, SendPhoto)]
    assert len(photos) == 1
    await bot.session.close()
