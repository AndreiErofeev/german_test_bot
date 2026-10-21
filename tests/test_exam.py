"""Exam simulation (issue #9): composition draw, pure scoring, finalize, and
the bot flow's no-feedback + resumability guarantees.

Seeds its own question pool per test (the db_session fixture starts empty)
rather than depending on content/questions.json, so composition counts are
exact and independent of the real catalog's size.
"""

from __future__ import annotations

import asyncio
import html
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageCaption,
    EditMessageReplyMarkup,
    EditMessageText,
    SendMessage,
)
from sqlalchemy import select

from backend.bot.handlers import exam as exam_handlers
from backend.bot.handlers.exam import _send_exam_question
from backend.bot.setup import build_dispatcher
from backend.core import ads
from backend.core.config import get_settings
from backend.core.exam import (
    EXAM_GENERAL_COUNT,
    EXAM_PASS_MARK,
    EXAM_QUESTION_COUNT,
    EXAM_STATE_COUNT,
    MAX_MISSED_LISTED,
    WEAK_AREA_TEXT_LIMIT,
    ExamResult,
    MissedQuestion,
    draw_exam_questions,
    finalize_exam,
    is_expired,
    record_exam_answer,
    render_result_card,
    score_exam,
)
from backend.core.i18n import t
from backend.core.models import AdSlot, Attempt, ExamSession, Question, SrsState, User
from tests.telegram_fakes import FAKE_BOT_USERNAME, callback_update, make_bot, message_update


@pytest.fixture
def webapp_url(monkeypatch):
    monkeypatch.setenv("WEBAPP_URL", "https://example.com/miniapp")
    get_settings.cache_clear()
    yield "https://example.com/miniapp"
    get_settings.cache_clear()


@pytest.fixture
def no_webapp_url(monkeypatch):
    """Force the "Mini App not deployed" case regardless of the developer's
    local `.env`. `Settings.webapp_url` defaults to "" but is also read from
    `.env` (`SettingsConfigDict(env_file=".env")`), so a machine that has
    WEBAPP_URL set — as any machine doing live Mini App testing does — would
    otherwise see the dashboard button and fail the negative assertion.
    Setting the env var empty overrides the `.env` value.
    """
    monkeypatch.setenv("WEBAPP_URL", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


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


async def _seed_pool(db_session, bundesland: str = "BY") -> tuple[list[Question], list[Question]]:
    general = await _seed_questions(db_session, "general", EXAM_GENERAL_COUNT)
    state = await _seed_questions(db_session, bundesland, EXAM_STATE_COUNT)
    return general, state


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=42, ui_lang="de", translation_lang="none", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _make_exam_session(
    db_session, user: User, question_ids: list[int], answers: dict, started_at=None
) -> ExamSession:
    exam_session = ExamSession(
        user_id=user.id,
        bundesland=user.bundesland,
        question_ids=question_ids,
        answers=answers,
        started_at=started_at or datetime.now(tz=UTC),
    )
    db_session.add(exam_session)
    await db_session.commit()
    await db_session.refresh(exam_session)
    return exam_session


# --- composition ---------------------------------------------------------------


async def test_draw_exam_questions_composition(db_session):
    general = await _seed_questions(db_session, "general", 35)
    state = await _seed_questions(db_session, "BY", 5)

    ids = await draw_exam_questions(db_session, "BY", rng=random.Random(42))

    assert len(ids) == EXAM_QUESTION_COUNT
    assert len(set(ids)) == EXAM_QUESTION_COUNT  # drawn without replacement

    general_ids = {q.id for q in general}
    state_ids = {q.id for q in state}
    assert set(ids) <= general_ids | state_ids
    assert sum(1 for i in ids if i in general_ids) == EXAM_GENERAL_COUNT
    assert sum(1 for i in ids if i in state_ids) == EXAM_STATE_COUNT


async def test_draw_exam_questions_is_deterministic_given_a_seeded_rng(db_session):
    await _seed_questions(db_session, "general", 35)
    await _seed_questions(db_session, "BY", 5)

    ids_a = await draw_exam_questions(db_session, "BY", rng=random.Random(7))
    ids_b = await draw_exam_questions(db_session, "BY", rng=random.Random(7))

    assert ids_a == ids_b


# --- scoring (pure) --------------------------------------------------------------


def test_score_exam_all_correct_scores_full_marks():
    correct = {i: 0 for i in range(EXAM_QUESTION_COUNT)}
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT)}
    assert score_exam(correct, answers) == EXAM_QUESTION_COUNT


def test_score_exam_unanswered_counts_as_wrong():
    correct = {0: 1, 1: 2, 2: 3}
    answers = {"0": 1}  # 1 and 2 unanswered
    assert score_exam(correct, answers) == 1


def test_score_exam_mixed_answers_counts_only_correct_ones():
    correct = {0: 0, 1: 1, 2: 2, 3: 3}
    answers = {"0": 0, "1": 1, "2": 0, "3": 3}  # index 2 wrong
    assert score_exam(correct, answers) == 3


def test_score_exam_pass_boundary_16_vs_17():
    correct = {i: 0 for i in range(EXAM_QUESTION_COUNT)}
    answers_16 = {str(i): 0 for i in range(16)}
    answers_17 = {str(i): 0 for i in range(17)}
    assert score_exam(correct, answers_16) == 16
    assert score_exam(correct, answers_17) == 17
    assert 16 < EXAM_PASS_MARK <= 17


# --- finalize ----------------------------------------------------------------


async def test_finalize_exam_sets_score_passed_and_finished_at(db_session):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    answers = {str(i): 0 for i in range(17)}  # 17 correct (correct_index=0), rest unanswered
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)

    result = await finalize_exam(db_session, exam_session, datetime.now(tz=UTC))

    assert result.score == 17
    assert result.passed is True
    assert exam_session.score == 17
    assert exam_session.passed is True
    assert exam_session.finished_at is not None


async def test_finalize_exam_below_pass_mark_is_not_passed(db_session):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    answers = {str(i): 0 for i in range(16)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)

    result = await finalize_exam(db_session, exam_session, datetime.now(tz=UTC))

    assert result.score == 16
    assert result.passed is False


async def test_finalize_exam_is_idempotent(db_session):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    answers = {str(i): 0 for i in range(20)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)

    now1 = datetime.now(tz=UTC)
    result1 = await finalize_exam(db_session, exam_session, now1)
    finished_at_1 = exam_session.finished_at

    # A second call — even with more "correct" answers added and a later
    # `now` — must not recompute.
    exam_session.answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT)}
    result2 = await finalize_exam(db_session, exam_session, now1 + timedelta(hours=1))

    assert result1.score == 20
    assert result2.score == 20
    assert exam_session.finished_at == finished_at_1


async def test_finalize_exam_missed_questions_list_has_scope_and_catalog_number(db_session):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    # index 0: correct; index 1: wrong; index 2: unanswered (also wrong)
    answers = {"0": 0, "1": 1}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)

    result = await finalize_exam(db_session, exam_session, datetime.now(tz=UTC))

    missed_keys = {(m.scope, m.catalog_number) for m in result.missed}
    assert (general[0].scope, general[0].catalog_number) not in missed_keys
    assert (general[1].scope, general[1].catalog_number) in missed_keys
    assert (general[2].scope, general[2].catalog_number) in missed_keys


async def test_finalize_exam_missed_list_is_capped(db_session):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {})  # all unanswered

    result = await finalize_exam(db_session, exam_session, datetime.now(tz=UTC))

    assert len(result.missed) == MAX_MISSED_LISTED


# --- record_exam_answer (regression: stale/forged-index guard) -----------------
# `record_exam_answer` is imported locally in each test (not at module level)
# so that on pre-fix code — where it doesn't exist yet — only these specific
# tests fail with an ImportError, instead of an import-time failure taking
# down every other test in this module (including the bot-flow regression
# tests below, which must fail on behavior, not on collection).


async def test_record_exam_answer_accepts_the_expected_index(db_session):
    from backend.core.exam import record_exam_answer

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {})

    outcome = await record_exam_answer(db_session, exam_session, 0, 0)

    assert outcome.accepted is True
    assert outcome.expected_index == 0
    assert exam_session.answers == {"0": 0}

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].mode == "exam"
    assert attempts[0].chosen_option == 0
    assert attempts[0].is_correct is True  # _seed_questions sets correct_index=0


async def test_record_exam_answer_refuses_a_duplicate_or_mismatched_index(db_session):
    from backend.core.exam import record_exam_answer

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {"0": 0})

    outcome = await record_exam_answer(db_session, exam_session, 0, 1)  # index 0 already answered

    assert outcome.accepted is False
    assert outcome.expected_index == 1
    assert exam_session.answers == {"0": 0}  # unchanged

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []  # no duplicate row


@pytest.mark.parametrize("index", [40, -1])
async def test_record_exam_answer_refuses_an_out_of_range_index_without_raising(db_session, index):
    from backend.core.exam import record_exam_answer

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {})

    outcome = await record_exam_answer(db_session, exam_session, index, 0)

    assert outcome.accepted is False
    assert outcome.expected_index == 0
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []


@pytest.mark.parametrize("chosen_index", [-1, 7])
async def test_record_exam_answer_refuses_an_out_of_range_chosen_index(db_session, chosen_index):
    from backend.core.exam import record_exam_answer

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {})

    outcome = await record_exam_answer(db_session, exam_session, 0, chosen_index)

    assert outcome.accepted is False
    assert outcome.expected_index == 0
    assert exam_session.answers == {}
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []


# --- is_expired (pure) -----------------------------------------------------------


class _FakeExamSession:
    def __init__(self, started_at):
        self.started_at = started_at


def test_is_expired_false_within_the_hour():
    exam_session = _FakeExamSession(datetime.now(tz=UTC) - timedelta(minutes=59))
    assert is_expired(exam_session, datetime.now(tz=UTC)) is False


def test_is_expired_true_past_the_hour():
    exam_session = _FakeExamSession(datetime.now(tz=UTC) - timedelta(minutes=61))
    assert is_expired(exam_session, datetime.now(tz=UTC)) is True


# --- result card / ad slot (pure renderer) ----------------------------------------


def test_render_result_card_has_no_ad_line_without_an_ad():
    text = render_result_card(ExamResult(score=20, passed=True, missed=[]), "de")
    assert "🔸" not in text
    assert t("de", "ad_label") not in text


def test_render_result_card_appends_the_ad_as_an_escaped_link():
    ad = AdSlot(slot="exam_result", text="Kurs <b> & mehr", link_url="https://example.com/?a=1&b=2")

    text = render_result_card(ExamResult(score=20, passed=True, missed=[]), "de", ad)

    assert text.endswith(
        '\n\n🔸 Anzeige: <a href="https://example.com/?a=1&amp;b=2">Kurs &lt;b&gt; &amp; mehr</a>'
    )


def test_render_result_card_ad_without_link_is_plain_escaped_text_with_localized_label():
    ad = AdSlot(slot="exam_result", text='Say "hi" <now>', link_url=None)

    text = render_result_card(ExamResult(score=20, passed=True, missed=[]), "en", ad)

    assert text.endswith("\n\n🔸 Ad: Say &quot;hi&quot; &lt;now&gt;")


def test_render_result_card_shows_score_and_pass_fail():
    passed_text = render_result_card(ExamResult(score=20, passed=True, missed=[]), "de")
    failed_text = render_result_card(ExamResult(score=10, passed=False, missed=[]), "de")
    assert "20/33" in passed_text
    assert "Bestanden" in passed_text
    assert "10/33" in failed_text
    assert "Nicht bestanden" in failed_text


def test_render_result_card_lists_missed_questions_when_topics_are_null():
    # Today the whole catalog has null topics, so the weak-area section falls
    # back to a "scope #catalog_number" listing of the missed questions.
    missed = [
        MissedQuestion(scope="general", catalog_number=12, topic=None),
        MissedQuestion(scope="BY", catalog_number=3, topic=None),
    ]
    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")
    assert "Allgemein #12" in text
    assert "BY #3" in text


def test_render_result_card_localizes_the_general_scope():
    # QA 2026-10-02 #19: the scope word "general" was English everywhere.
    missed = [MissedQuestion(scope="general", catalog_number=12, topic=None, text="Frage?")]
    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "ru")
    assert "(Общий #12)" in text
    assert "general" not in text


def test_render_result_card_says_how_many_missed_questions_are_not_listed():
    # QA 2026-10-02 #8: 16 wrong, 10 listed, and no hint about the other 6.
    missed = [
        MissedQuestion(scope="general", catalog_number=i, topic=None, text="Frage?")
        for i in range(MAX_MISSED_LISTED)
    ]
    text = render_result_card(ExamResult(score=17, passed=True, missed=missed), "en")
    assert t("en", "exam_missed_more").format(count=6) in text


def test_render_result_card_has_no_more_line_when_every_miss_is_listed():
    missed = [MissedQuestion(scope="general", catalog_number=1, topic=None, text="Frage?")]
    text = render_result_card(ExamResult(score=32, passed=True, missed=missed), "en")
    assert "+" not in text


def test_render_result_card_groups_by_topic_when_topics_are_set():
    # Forward-compatible branch: if topics ever exist, group missed by topic.
    missed = [
        MissedQuestion(scope="general", catalog_number=12, topic="Geschichte"),
        MissedQuestion(scope="general", catalog_number=45, topic="Geschichte"),
        MissedQuestion(scope="general", catalog_number=7, topic="Grundrechte"),
    ]
    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")
    assert "Geschichte (2)" in text
    assert "Grundrechte (1)" in text
    assert "#12" not in text  # topic-grouped mode doesn't list catalog numbers


# --- result card localization (issue #19) -------------------------------------


def test_render_result_card_localizes_score_verdict_and_headers_in_russian():
    passed = render_result_card(ExamResult(score=20, passed=True, missed=[]), "ru")
    assert t("ru", "exam_score_line").format(score=20, total=EXAM_QUESTION_COUNT) in passed
    assert t("ru", "exam_passed") in passed

    missed = [MissedQuestion(scope="general", catalog_number=12, topic=None, text="Frage?")]
    failed = render_result_card(ExamResult(score=10, passed=False, missed=missed), "ru")
    assert t("ru", "exam_failed") in failed
    assert t("ru", "exam_missed_questions_header") in failed


def test_render_result_card_localizes_weak_topics_header_in_russian():
    missed = [
        MissedQuestion(scope="general", catalog_number=12, topic="Geschichte"),
        MissedQuestion(scope="general", catalog_number=45, topic="Geschichte"),
    ]
    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "ru")
    assert t("ru", "exam_weak_topics_header") in text
    assert "Geschichte (2)" in text  # the topic name itself isn't translated


def test_render_result_card_weak_areas_show_truncated_question_text_with_scope_suffix():
    long_text = (
        "Wie heißt die Hauptstadt der Bundesrepublik Deutschland und in welchem Bundesland "
        "liegt sie, und welche Stadt war früher die Hauptstadt der Bundesrepublik?"
    )
    missed = [MissedQuestion(scope="general", catalog_number=47, topic=None, text=long_text)]

    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")

    assert "(Allgemein #47)" in text
    assert long_text not in text  # truncated, not the full stem
    assert "…" in text


def test_render_result_card_weak_area_truncation_cuts_at_a_word_boundary():
    # QA 2026-10-02 #9: lines were cut mid-word at ~60 characters.
    long_text = "Abcdef " * 40
    missed = [MissedQuestion(scope="general", catalog_number=1, topic=None, text=long_text)]

    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")

    line = next(line for line in text.splitlines() if line.startswith("• "))
    stem = line.removeprefix("• ").removesuffix(" (Allgemein #1)")
    assert stem.endswith("Abcdef…")
    assert len(stem) <= WEAK_AREA_TEXT_LIMIT


def test_render_result_card_completion_stem_shows_the_correct_answer():
    # QA 2026-10-02 #9: "In Deutschland …" alone does not tell the topic.
    missed = [
        MissedQuestion(
            scope="general",
            catalog_number=252,
            topic=None,
            text="In Deutschland …",
            answer="darf man seine Meinung frei sagen.",
        )
    ]

    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")

    assert "• In Deutschland … darf man seine Meinung frei sagen. (Allgemein #252)" in text


def _weak_area_stem(text: str, suffix: str) -> str:
    line = next(line for line in text.splitlines() if line.startswith("• "))
    return line.removeprefix("• ").removesuffix(f" ({suffix})")


def test_render_result_card_long_completion_stem_keeps_the_whole_answer():
    # Review finding: the answer was appended, then the whole line cut to the
    # limit, so a long "…" stem lost the answer (and could end in "……").
    stem = "Wörter " * 13 + "Deutschland …"  # ~95 characters
    answer = "darf man seine Meinung frei sagen."
    missed = [
        MissedQuestion(scope="general", catalog_number=7, topic=None, text=stem, answer=answer)
    ]

    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")

    line = _weak_area_stem(text, "Allgemein #7")
    assert line.endswith(f"… {answer}")
    assert "……" not in line
    assert len(line) <= WEAK_AREA_TEXT_LIMIT


def test_render_result_card_ascii_ellipsis_stem_shows_the_answer():
    missed = [
        MissedQuestion(
            scope="general", catalog_number=9, topic=None, text="In Deutschland ...", answer="x y."
        )
    ]

    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")

    assert "• In Deutschland ... x y. (Allgemein #9)" in text


def test_render_result_card_every_real_completion_stem_shows_its_answer():
    catalog = json.loads(
        (Path(__file__).parent.parent / "content" / "questions.json").read_text("utf-8")
    )
    stems = [
        q for q in catalog["questions"] if q["text_de"].rstrip().endswith(("…", "..."))
    ]
    assert stems
    for q in stems:
        answer = q["options"][q["correct_index"]]
        missed = [
            MissedQuestion(
                scope=q["scope"],
                catalog_number=q["catalog_number"],
                topic=None,
                text=q["text_de"],
                answer=answer,
            )
        ]
        text = render_result_card(ExamResult(score=0, passed=False, missed=missed), "de")
        assert html.escape(answer) in text, q["catalog_number"]
        assert "……" not in text, q["catalog_number"]


def test_render_result_card_completion_stem_keeps_the_words_just_before_the_ellipsis():
    stem = 'Wofür stand der Ausdruck "Eiserner Vorhang"? Für die Abschottung …'
    answer = "des Warschauer Pakts gegen den Westen"
    missed = [
        MissedQuestion(scope="general", catalog_number=185, topic=None, text=stem, answer=answer)
    ]

    text = render_result_card(ExamResult(score=0, passed=False, missed=missed), "de")

    line = _weak_area_stem(text, "Allgemein #185")
    assert "Abschottung … " + answer in line
    assert len(html.unescape(line)) <= WEAK_AREA_TEXT_LIMIT


def test_render_result_card_every_real_completion_stem_keeps_its_last_word():
    catalog = json.loads(
        (Path(__file__).parent.parent / "content" / "questions.json").read_text("utf-8")
    )
    for q in catalog["questions"]:
        stem = q["text_de"].rstrip()
        if not stem.endswith(("…", "...")):
            continue
        last_word = stem.removesuffix("…").removesuffix("...").split()[-1]
        missed = [
            MissedQuestion(
                scope=q["scope"],
                catalog_number=q["catalog_number"],
                topic=None,
                text=q["text_de"],
                answer=q["options"][q["correct_index"]],
            )
        ]
        text = render_result_card(ExamResult(score=0, passed=False, missed=missed), "de")
        assert f"{html.escape(last_word)} …" in text or f"{html.escape(last_word)} ..." in text, (
            q["scope"],
            q["catalog_number"],
        )


async def test_finalize_exam_missed_question_carries_the_correct_answer(db_session):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {"0": 1})

    result = await finalize_exam(db_session, exam_session, datetime.now(tz=UTC))

    assert result.missed[0].answer == "A"  # options A-D, correct_index 0


def test_render_result_card_missed_question_text_under_the_limit_is_shown_in_full():
    missed = [MissedQuestion(scope="BY", catalog_number=3, topic=None, text="Kurze Frage?")]

    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")

    assert "Kurze Frage? (BY #3)" in text


def test_render_result_card_escapes_html_special_characters_in_missed_question_text():
    # The result card is sent under Telegram's HTML parse mode; question text
    # is content-derived and must be escaped even though today's catalog is
    # HTML-inert.
    missed = [
        MissedQuestion(scope="general", catalog_number=1, topic=None, text="A & B <script>?")
    ]

    text = render_result_card(ExamResult(score=10, passed=False, missed=missed), "de")

    assert "A &amp; B &lt;script&gt;?" in text
    assert "<script>" not in text


# --- per-presentation option shuffle (issue #15) ------------------------------
# _send_exam_question is exercised directly (not via the full /exam command)
# so the target question/index is pinned, independent of draw_exam_questions'
# own randomization.


class _FakeTarget:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def answer(self, text, reply_markup=None):
        self.calls.append(("text", text, reply_markup))
        return SimpleNamespace(message_id=len(self.calls))

    async def answer_photo(self, photo, caption=None, reply_markup=None):
        self.calls.append(("photo", caption, reply_markup))
        return SimpleNamespace(message_id=len(self.calls))


async def test_send_exam_question_shuffles_options_and_keyboard_carries_catalog_indices(
    db_session, monkeypatch
):
    question = (await _seed_questions(db_session, "general", 1))[0]  # options A,B,C,D; correct=0
    user = await _seed_user(db_session)
    exam_session = await _make_exam_session(db_session, user, [question.id], {})
    monkeypatch.setattr(
        "backend.bot.handlers.exam.exam_option_perm", lambda exam_session, index, options: "3210"
    )
    target = _FakeTarget()

    await _send_exam_question(target, db_session, exam_session, 0, user.ui_lang)

    text = target.calls[0][1]
    assert "1. D" in text
    assert "2. C" in text
    assert "3. B" in text
    assert "4. A" in text  # the correct option, now shown last

    keyboard = target.calls[0][2]
    buttons = keyboard.inline_keyboard[0]
    assert [b.callback_data for b in buttons] == [
        f"exam:{exam_session.id}:0:3",
        f"exam:{exam_session.id}:0:2",
        f"exam:{exam_session.id}:0:1",
        f"exam:{exam_session.id}:0:0",
    ]


async def test_send_exam_question_uses_the_exams_stable_option_order(db_session):
    """The bot shows each exam question's options in the same order as the
    Mini App, and the same order again on a resend."""
    from backend.core.exam import exam_option_perm

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    questions = general + state
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})
    target = _FakeTarget()

    for index in range(10):
        await _send_exam_question(target, db_session, exam_session, index, user.ui_lang)
        await _send_exam_question(target, db_session, exam_session, index, user.ui_lang)

    for index in range(10):
        perm = exam_option_perm(exam_session, index, questions[index].options)
        expected = [f"exam:{exam_session.id}:{index}:{d}" for d in perm]
        for call in target.calls[2 * index : 2 * index + 2]:
            assert [b.callback_data for b in call[2].inline_keyboard[0]] == expected


async def test_send_exam_question_never_shuffles_a_placeholder_image_question(db_session):
    question = Question(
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
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    user = await _seed_user(db_session)
    exam_session = await _make_exam_session(db_session, user, [question.id], {})

    # Real (unseeded) randomness across many presentations - display order
    # and every button's callback data must stay identity every time.
    for _ in range(20):
        target = _FakeTarget()
        await _send_exam_question(target, db_session, exam_session, 0, user.ui_lang)
        keyboard = target.calls[0][2]
        buttons = keyboard.inline_keyboard[0]
        assert [b.callback_data for b in buttons] == [
            f"exam:{exam_session.id}:0:0",
            f"exam:{exam_session.id}:0:1",
            f"exam:{exam_session.id}:0:2",
            f"exam:{exam_session.id}:0:3",
        ]


# --- bot flow (handler tests via the real dispatcher) -----------------------------


async def test_exam_command_without_bundesland_prompts_to_finish_onboarding(
    db_session, db_sessionmaker
):
    await _seed_user(db_session, bundesland=None)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("de", "needs_onboarding")

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert sessions == []
    await bot.session.close()


async def test_exam_command_without_bundesland_is_localized(db_session, db_sessionmaker):
    await _seed_user(db_session, bundesland=None, ui_lang="ru")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[0].text == t("ru", "needs_onboarding")
    await bot.session.close()


async def test_exam_command_with_no_session_shows_framing_and_creates_nothing(
    db_session, db_sessionmaker
):
    await _seed_pool(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert sessions == []  # nothing drawn until Start is tapped

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("de", "exam_framing_intro")
    buttons = [b for row in sent[0].reply_markup.inline_keyboard for b in row]
    assert [b.callback_data for b in buttons] == ["examstart:go", "examstart:cancel"]
    assert buttons[0].text == t("de", "exam_start_button")
    assert buttons[1].text == t("de", "exam_cancel_button")
    await bot.session.close()


async def test_exam_command_framing_is_localized(db_session, db_sessionmaker):
    await _seed_pool(db_session)
    await _seed_user(db_session, ui_lang="tr")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[0].text == t("tr", "exam_framing_intro")
    await bot.session.close()


async def test_exam_start_confirm_draws_session_and_sends_q1(db_session, db_sessionmaker):
    await _seed_pool(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    await dp.feed_update(
        bot,
        callback_update(update_id=2, chat_id=42, message_id=10, data="examstart:go", text="..."),
    )

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert len(sessions) == 1
    assert len(sessions[0].question_ids) == EXAM_QUESTION_COUNT
    assert sessions[0].answers == {}
    assert sessions[0].finished_at is None

    # the framing message's keyboard is cleared (test-and-set), and Q1 is a
    # freshly sent message, not an edit of the framing message
    clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert len(clears) == 1
    assert clears[0].reply_markup.inline_keyboard == []

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 2  # framing + Q1
    assert "Frage 1/33" in sent[1].text
    await bot.session.close()


async def test_exam_start_confirm_with_no_bundesland_shows_onboarding_and_creates_nothing(
    db_session, db_sessionmaker
):
    # Regression: a Start tap on a leftover framing message after /delete_me
    # removed and re-created the user row (no bundesland set again) used to
    # reach draw_exam_questions and crash on rng.sample([], ...) — only
    # handle_exam_command re-checked bundesland, not this confirm handler.
    # Seeding a user row with bundesland=None directly simulates that state.
    await _seed_pool(db_session)
    await _seed_user(db_session, bundesland=None)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(update_id=1, chat_id=42, message_id=10, data="examstart:go", text="..."),
    )

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert sessions == []

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("de", "needs_onboarding")
    await bot.session.close()


async def test_exam_start_cancel_edits_message_and_creates_nothing(db_session, db_sessionmaker):
    await _seed_pool(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    await dp.feed_update(
        bot,
        callback_update(
            update_id=2, chat_id=42, message_id=10, data="examstart:cancel", text="..."
        ),
    )

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert sessions == []

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert len(edits) == 1
    assert edits[0].text == t("de", "exam_cancelled")
    assert edits[0].reply_markup.inline_keyboard == []

    # cancel never sends a new message
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1  # framing only
    await bot.session.close()


async def test_duplicate_exam_start_confirm_tap_creates_only_one_session(
    db_session, db_sessionmaker
):
    await _seed_pool(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))
    tap = dict(chat_id=42, message_id=10, data="examstart:go", text="...")

    await dp.feed_update(bot, callback_update(update_id=2, **tap))
    await dp.feed_update(bot, callback_update(update_id=3, **tap))

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert len(sessions) == 1

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 2  # framing + one Q1, not two

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2  # both taps still get their spinner cleared
    await bot.session.close()


async def test_exam_start_confirm_from_a_second_framing_message_resumes_instead_of_duplicating(
    db_session, db_sessionmaker
):
    # Two /exam invocations before either Start tap land as two distinct
    # framing messages; tapping Start on both must not create two sessions -
    # the second tap's one-in-progress guard resumes the first tap's session.
    await _seed_pool(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))
    await dp.feed_update(bot, message_update(update_id=2, chat_id=42, text="/exam"))

    await dp.feed_update(
        bot,
        callback_update(update_id=3, chat_id=42, message_id=10, data="examstart:go", text="..."),
    )
    await dp.feed_update(
        bot,
        callback_update(update_id=4, chat_id=42, message_id=11, data="examstart:go", text="..."),
    )

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert len(sessions) == 1
    await bot.session.close()


async def test_exam_answer_gives_no_feedback_and_advances(db_session, db_sessionmaker):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {})
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:0:0",
            text="...",
        ),
    )

    # no reveal: only the keyboard is cleared, never a text/caption edit
    assert not any(isinstance(c, (EditMessageText, EditMessageCaption)) for c in bot.session.calls)
    clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert len(clears) == 1
    assert clears[0].reply_markup.inline_keyboard == []

    # advanced to the next question
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert "Frage 2/33" in sent[0].text

    # recorded as an Attempt(mode="exam"); SRS is practice-only, untouched
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].mode == "exam"
    srs_rows = (await db_session.execute(select(SrsState))).scalars().all()
    assert srs_rows == []

    await db_session.refresh(exam_session)
    assert exam_session.answers == {"0": 0}
    await bot.session.close()


async def test_exam_answer_skips_questions_already_answered_in_the_mini_app(
    db_session, db_sessionmaker
):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    # Indices 1 and 2 were answered out of order in the Mini App.
    exam_session = await _make_exam_session(db_session, user, question_ids, {"1": 0, "2": 0})
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"exam:{exam_session.id}:0:0", text="..."
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert "Frage 4/33" in sent[0].text
    await bot.session.close()


async def test_answering_all_questions_finalizes_and_sends_result_card(db_session, db_sessionmaker):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    # 0..31 already answered correctly; only the last question is left
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}:0",
            text="...",
        ),
    )

    await db_session.refresh(exam_session)
    assert exam_session.finished_at is not None
    assert exam_session.score == EXAM_QUESTION_COUNT
    assert exam_session.passed is True

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert f"{EXAM_QUESTION_COUNT}/33" in sent[0].text
    assert "Bestanden" in sent[0].text

    # share button, built from the (fake) bot's own username
    button = sent[0].reply_markup.inline_keyboard[0][0]
    assert button.url.startswith("https://t.me/share/url?")
    assert FAKE_BOT_USERNAME in button.url
    await bot.session.close()


async def _finish_exam_and_get_card(db_session, db_sessionmaker, full: bool = False):
    """Finish an exam through the bot; the card text, or the SendMessage with `full`."""
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    await build_dispatcher(sessionmaker=db_sessionmaker).feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}:0",
            text="...",
        ),
    )
    await bot.session.close()
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    return sent[0] if full else sent[0].text


async def test_result_card_has_no_ad_trace_with_no_ad_rows(db_session, db_sessionmaker):
    text = await _finish_exam_and_get_card(db_session, db_sessionmaker)

    assert "🔸" not in text
    assert t("de", "ad_label") not in text


async def test_result_card_has_no_ad_when_only_the_mini_app_slots_are_on(
    db_session, db_sessionmaker
):
    await ads.set_text(db_session, "exam_result", "Exam ad (off)")
    for slot in ads.MINIAPP_SLOTS:
        await ads.set_text(db_session, slot, "Banner ad")
        await ads.set_enabled(db_session, slot, True)

    text = await _finish_exam_and_get_card(db_session, db_sessionmaker)

    assert "🔸" not in text
    assert "ad (off)" not in text
    assert "Banner ad" not in text


async def test_result_card_shows_the_enabled_exam_result_ad(db_session, db_sessionmaker):
    await ads.set_text(db_session, "exam_result", "Sprachkurs")
    await ads.set_link(db_session, "exam_result", "https://example.com/kurs")
    await ads.set_enabled(db_session, "exam_result", True)

    card = await _finish_exam_and_get_card(db_session, db_sessionmaker, full=True)

    assert card.text.endswith('🔸 Anzeige: <a href="https://example.com/kurs">Sprachkurs</a>')
    assert card.link_preview_options.is_disabled is True


async def test_result_card_has_no_dashboard_button_without_webapp_url(
    db_session, db_sessionmaker, no_webapp_url
):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}:0",
            text="...",
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    buttons = [btn for row in sent[0].reply_markup.inline_keyboard for btn in row]
    assert len(buttons) == 1  # share only
    await bot.session.close()


async def test_result_card_has_dashboard_button_beside_share_when_webapp_url_set(
    db_session, db_sessionmaker, webapp_url
):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}:0",
            text="...",
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    row = sent[0].reply_markup.inline_keyboard[0]
    assert len(row) == 2
    assert row[0].url.startswith("https://t.me/share/url?")  # share stays first
    assert row[1].text == t("de", "open_dashboard")
    assert row[1].web_app.url == webapp_url
    await bot.session.close()


async def test_exam_command_resumes_at_first_unanswered_question(db_session, db_sessionmaker):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    answers = {str(i): 0 for i in range(5)}  # indices 0..4 already answered
    await _make_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert "Frage 6/33" in sent[0].text  # index 5 (0-based) -> "Frage 6"

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert len(sessions) == 1  # resumed, no new session created
    await bot.session.close()


async def test_exam_question_header_is_localized(db_session, db_sessionmaker):
    # QA 2026-10-02 #13: "Frage N/33" was German in every UI language.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session, ui_lang="ru")
    question_ids = [q.id for q in general] + [q.id for q in state]
    await _make_exam_session(db_session, user, question_ids, {"0": 0})
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[-1].text.startswith("Вопрос 2/33")
    await bot.session.close()


async def test_exam_answer_survives_a_simulated_restart(db_session, db_sessionmaker):
    """No in-memory session state exists to lose: build a brand-new
    dispatcher (as a fresh process would) and drive an answer for a session
    that a *different* dispatcher instance created.
    """
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {"0": 0})

    bot = make_bot()
    dp_after_restart = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp_after_restart.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:1:0",
            text="...",
        ),
    )

    await db_session.refresh(exam_session)
    assert exam_session.answers == {"0": 0, "1": 0}

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert "Frage 3/33" in sent[0].text
    await bot.session.close()


async def test_exam_messages_never_show_progress_circles(db_session, db_sessionmaker):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    last = len(question_ids) - 1
    answers = {str(i): 0 for i in range(last - 1)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    for update_id, index in ((1, last - 1), (2, last)):  # a next question, then the result
        await db_session.refresh(exam_session)
        exam_session.question_message_id = 10 + update_id
        await db_session.commit()
        await dp.feed_update(
            bot,
            callback_update(
                update_id=update_id, chat_id=42, message_id=10 + update_id,
                data=f"exam:{exam_session.id}:{index}:0", text="...",
            ),
        )

    texts = [c.text for c in bot.session.calls if isinstance(c, SendMessage)]
    assert texts[0].startswith("Frage 33/33")
    assert len(texts) == 2  # the result card
    assert not any(circle in text for text in texts for circle in "🟢🔴⚪")
    await bot.session.close()


async def test_exam_answer_after_expiry_finalizes_instead_of_recording(db_session, db_sessionmaker):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    exam_session = await _make_exam_session(db_session, user, question_ids, {}, started_at=started)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"exam:{exam_session.id}:0:0", text="..."
        ),
    )

    await db_session.refresh(exam_session)
    assert exam_session.finished_at is not None
    assert exam_session.score == 0  # every question, including the tapped one, counts as wrong
    assert exam_session.answers == {}  # the too-late tap is not recorded

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert "0/33" in sent[0].text
    await bot.session.close()


async def test_exam_command_on_expired_session_finalizes_and_shows_result(
    db_session, db_sessionmaker
):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    answers = {str(i): 0 for i in range(10)}
    exam_session = await _make_exam_session(
        db_session, user, question_ids, answers, started_at=started
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))

    await db_session.refresh(exam_session)
    assert exam_session.finished_at is not None
    assert exam_session.score == 10
    assert exam_session.passed is False

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert "10/33" in sent[0].text
    await bot.session.close()


async def test_duplicate_exam_answer_callback_records_one_attempt_and_answers_both(
    db_session, db_sessionmaker
):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {})
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    tap = dict(chat_id=42, message_id=10, data=f"exam:{exam_session.id}:0:0", text="...")

    await dp.feed_update(bot, callback_update(update_id=1, **tap))
    await dp.feed_update(bot, callback_update(update_id=2, **tap))

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1  # only one "next question" sent, not two

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2  # both taps still get their spinner cleared
    await bot.session.close()


async def test_stale_keyboard_answer_from_a_different_message_does_not_overwrite_or_duplicate(
    db_session, db_sessionmaker
):
    # Unlike test_duplicate_exam_answer_callback_records_one_attempt_and_answers_both
    # above (same message_id, already caught by try_edit's not-modified
    # test-and-set), this simulates a genuinely stale keyboard: an older
    # /exam message - e.g. left over from a resend on resume - still carries
    # live buttons for an index that's since been answered elsewhere.
    # try_edit succeeds here (a distinct, never-before-edited fake message),
    # so only record_exam_answer's index check can catch it.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {})
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:0:0",
            text="...",
        ),
    )
    # the stale tap: a different message, same index, a different chosen
    # option so an overwrite would be unmistakable
    await dp.feed_update(
        bot,
        callback_update(
            update_id=2,
            chat_id=42,
            message_id=11,
            data=f"exam:{exam_session.id}:0:1",
            text="...",
        ),
    )

    await db_session.refresh(exam_session)
    assert exam_session.answers == {"0": 0}  # first value kept, not overwritten

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].chosen_option == 0

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1  # only the first tap's "next question", not a second

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2  # both taps still get their spinner cleared
    await bot.session.close()


async def test_tap_on_an_already_answered_exam_question_gets_a_toast(db_session, db_sessionmaker):
    # QA 2026-10-02 #6a: the question was answered in the Mini App; a tap on
    # the bot's copy lost its buttons with no feedback.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {"0": 0})
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"exam:{exam_session.id}:0:1", text="..."
        ),
    )

    clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert len(clears) == 1
    assert clears[0].reply_markup.inline_keyboard == []
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert [a.text for a in acks] == [t("de", "exam_question_stale")]
    assert not [c for c in bot.session.calls if isinstance(c, SendMessage)]
    await db_session.refresh(exam_session)
    assert exam_session.answers == {"0": 0}
    await bot.session.close()


async def test_tap_on_an_exam_finished_elsewhere_says_so_and_shows_the_result(
    db_session, db_sessionmaker
):
    # QA 2026-10-02 #6b: the exam was finished in the Mini App; the bot's
    # question kept its buttons and a tap did nothing.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(
        db_session, user, question_ids, {str(i): 0 for i in range(EXAM_QUESTION_COUNT)}
    )
    await finalize_exam(db_session, exam_session, datetime.now(tz=UTC))
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    tap = dict(chat_id=42, message_id=10, data=f"exam:{exam_session.id}:1:0", text="...")

    await dp.feed_update(bot, callback_update(update_id=1, **tap))
    await dp.feed_update(bot, callback_update(update_id=2, **tap))  # duplicate

    clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert clears[0].reply_markup.inline_keyboard == []
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert acks[0].text == t("de", "exam_already_finished")
    assert len(acks) == 2
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1  # the result card, once
    assert f"{EXAM_QUESTION_COUNT}/33" in sent[0].text
    await bot.session.close()


async def test_tap_on_the_question_after_the_timer_finished_the_exam_sends_no_second_card(
    db_session, db_sessionmaker, monkeypatch
):
    # Review finding: the timer finish left the question's buttons live, so
    # a later tap took the "finished elsewhere" branch and sent the card again.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    exam_session = await _make_exam_session(db_session, user, question_ids, {}, started_at=started)
    exam_session.question_message_id = 10
    await db_session.commit()
    monkeypatch.setattr(exam_handlers, "EXAM_DURATION", timedelta(0))
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await exam_handlers._run_exam_timeout(db_sessionmaker, exam_session.id, bot, 42)
    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"exam:{exam_session.id}:0:0", text="..."
        ),
    )

    clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert clears[0].message_id == 10
    assert clears[0].reply_markup.inline_keyboard == []
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1  # the result card, once
    await bot.session.close()


async def test_double_tap_after_expiry_sends_one_result_card(db_session, db_sessionmaker):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    exam_session = await _make_exam_session(db_session, user, question_ids, {}, started_at=started)
    exam_session.question_message_id = 10
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    tap = dict(chat_id=42, message_id=10, data=f"exam:{exam_session.id}:0:0", text="...")

    await dp.feed_update(bot, callback_update(update_id=1, **tap))
    await dp.feed_update(bot, callback_update(update_id=2, **tap))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert "0/33" in sent[0].text
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2
    await bot.session.close()


async def test_second_exam_command_removes_the_buttons_of_the_old_question_copy(
    db_session, db_sessionmaker
):
    # QA 2026-10-02 #6c: a second /exam left two live copies of the question.
    await _seed_pool(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/exam"))
    await dp.feed_update(
        bot,
        callback_update(update_id=2, chat_id=42, message_id=10, data="examstart:go", text="..."),
    )
    first_copy = [c for c in bot.session.calls if isinstance(c, SendMessage)][-1]
    exam_session = (await db_session.execute(select(ExamSession))).scalars().one()
    await db_session.refresh(exam_session)
    first_copy_id = exam_session.question_message_id
    assert first_copy_id is not None
    bot.session.calls.clear()

    await dp.feed_update(bot, message_update(update_id=3, chat_id=42, text="/exam"))

    clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert [(c.message_id, c.reply_markup.inline_keyboard) for c in clears] == [
        (first_copy_id, [])
    ]
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text.startswith("Frage 1/33")
    assert first_copy.text.startswith("Frage 1/33")
    await db_session.refresh(exam_session)
    assert exam_session.question_message_id not in (None, first_copy_id)
    await bot.session.close()


async def test_exam_answer_with_forged_out_of_range_index_is_a_no_op(db_session, db_sessionmaker):
    # Regression: an index beyond question_ids (e.g. a forged/guessed
    # callback) used to index straight into exam_session.question_ids and
    # raise IndexError; record_exam_answer now refuses it as a plain
    # index-mismatch before ever touching question_ids.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {})
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:40:0",
            text="...",
        ),
    )

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []
    await db_session.refresh(exam_session)
    assert exam_session.answers == {}

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent == []  # no next question sent

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 1
    await bot.session.close()


async def test_exam_answer_from_a_non_owner_is_a_no_op(db_session, db_sessionmaker):
    # A forged/guessed session_id from user B must not touch user A's exam:
    # since the answer/Attempt writes are keyed off exam_session.user_id (the
    # owner, not the tapper), the handler must reject a non-owner outright.
    general, state = await _seed_pool(db_session)
    owner = await _seed_user(db_session, tg_user_id=42)
    await _seed_user(db_session, tg_user_id=99)  # the attacker, a distinct user
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, owner, question_ids, {})
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    # chat_id=99 => callback.from_user.id=99 => user B taps A's session
    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=99,
            message_id=10,
            data=f"exam:{exam_session.id}:0:0",
            text="...",
        ),
    )

    # nothing recorded, nothing advanced, nothing finalized
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []
    await db_session.refresh(exam_session)
    assert exam_session.answers == {}
    assert exam_session.finished_at is None
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent == []

    # but the callback is still acked so the attacker's client spinner clears
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 1
    await bot.session.close()


# --- no edit of a message whose buttons are already gone -------


async def test_tap_on_a_question_answered_elsewhere_then_exam_makes_no_pointless_edit(
    db_session, db_sessionmaker
):
    # Q1 answered in the Mini App, tap in the bot strips its buttons,
    # then /exam must not try to strip them again.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    exam_session = await _make_exam_session(db_session, user, question_ids, {"0": 0})
    exam_session.question_message_id = 10
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"exam:{exam_session.id}:0:1", text="..."
        ),
    )
    await dp.feed_update(bot, message_update(update_id=2, chat_id=42, text="/exam"))

    assert bot.session.not_modified == []
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[-1].text.startswith("Frage 2/33")
    await bot.session.close()


async def test_answering_the_last_exam_question_makes_no_pointless_edit(
    db_session, db_sessionmaker
):
    # The answer edit already removed the buttons; the finish must not
    # clear them a second time.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)
    exam_session.question_message_id = 10
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"exam:{exam_session.id}:{EXAM_QUESTION_COUNT - 1}:0",
            text="...",
        ),
    )

    assert bot.session.not_modified == []
    await db_session.refresh(exam_session)
    assert exam_session.finished_at is not None
    await bot.session.close()


async def test_expiry_tap_clears_the_buttons_when_the_exam_was_finished_concurrently(
    db_session, db_sessionmaker, monkeypatch
):
    # The Mini App finishes the exam between the handler's load and its row
    # lock: nobody else clears the bot's copy, so the tapped message must be
    # cleared exactly once.
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    question_ids = [q.id for q in general] + [q.id for q in state]
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    exam_session = await _make_exam_session(db_session, user, question_ids, {}, started_at=started)
    exam_session.question_message_id = 10
    await db_session.commit()

    def finished_meanwhile(session_row, now):
        async def finish():
            async with db_sessionmaker() as other:
                row = await other.get(ExamSession, session_row.id)
                row.finished_at = now
                row.score = 0
                row.passed = False
                await other.commit()

        pending.append(finish())
        return True

    pending: list = []
    monkeypatch.setattr(exam_handlers, "is_expired", finished_meanwhile)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    original = exam_handlers._finalize_and_send_result

    async def finish_then_finalize(*args, **kwargs):
        await pending.pop()
        return await original(*args, **kwargs)

    monkeypatch.setattr(exam_handlers, "_finalize_and_send_result", finish_then_finalize)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"exam:{exam_session.id}:0:0", text="..."
        ),
    )

    clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert [(c.message_id, c.reply_markup.inline_keyboard) for c in clears] == [(10, [])]
    assert bot.session.not_modified == []
    await bot.session.close()


def test_render_result_card_completion_stem_cut_never_starts_at_an_inner_ellipsis():
    stem = "Erster langer Satzteil mit vielen Wörtern … zweiter Teil des Satzes …"
    answer = "a" * 63
    missed = [
        MissedQuestion(scope="general", catalog_number=3, topic=None, text=stem, answer=answer)
    ]

    text = render_result_card(ExamResult(score=0, passed=False, missed=missed), "de")

    line = _weak_area_stem(text, "Allgemein #3")
    assert "……" not in line
    assert line == f"…zweiter Teil des Satzes … {answer}"


# --- Row lock: concurrent answers from two DB sessions --------------------------


async def _two_copies(db_sessionmaker, exam_session_id: int):
    """Two sessions, each with its own loaded copy of one exam session.

    Each session's ``scalar`` (the Attempt lookup) first waits up to 0.5 s
    for the other one to get there too, so without a lock both look up
    before either writes. With the lock, the second session is still
    waiting for the row, so the first one goes on after the timeout.
    """
    first, second = db_sessionmaker(), db_sessionmaker()
    copies = [await s.get(ExamSession, exam_session_id) for s in (first, second)]
    arrived = [asyncio.Event(), asyncio.Event()]
    for i, s in enumerate((first, second)):
        original = s.scalar

        async def scalar(*args, _i=i, _original=original, **kwargs):
            arrived[_i].set()
            try:
                await asyncio.wait_for(arrived[1 - _i].wait(), timeout=0.5)
            except TimeoutError:
                pass
            return await _original(*args, **kwargs)

        s.scalar = scalar
    return (first, second), copies


async def test_save_exam_answer_two_sessions_same_index_store_one_answer(
    db_session, db_sessionmaker
):
    from backend.core.exam import save_exam_answer

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    exam_session = await _make_exam_session(
        db_session, user, [q.id for q in general] + [q.id for q in state], {}
    )
    sessions, copies = await _two_copies(db_sessionmaker, exam_session.id)
    try:
        saved = await asyncio.gather(
            save_exam_answer(sessions[0], copies[0], 0, 1),
            save_exam_answer(sessions[1], copies[1], 0, 2),
        )
    finally:
        for s in sessions:
            await s.close()

    assert saved == [True, True]
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    await db_session.refresh(exam_session)
    assert exam_session.answers == {"0": attempts[0].chosen_option}


async def test_save_exam_answer_two_sessions_different_indices_keep_both(
    db_session, db_sessionmaker
):
    from backend.core.exam import save_exam_answer

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    exam_session = await _make_exam_session(
        db_session, user, [q.id for q in general] + [q.id for q in state], {}
    )
    sessions, copies = await _two_copies(db_sessionmaker, exam_session.id)
    try:
        saved = await asyncio.gather(
            save_exam_answer(sessions[0], copies[0], 3, 1),
            save_exam_answer(sessions[1], copies[1], 7, 2),
        )
    finally:
        for s in sessions:
            await s.close()

    assert saved == [True, True]
    await db_session.refresh(exam_session)
    assert exam_session.answers == {"3": 1, "7": 2}
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 2


async def test_record_exam_answer_two_sessions_same_index_accept_one(db_session, db_sessionmaker):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    exam_session = await _make_exam_session(
        db_session, user, [q.id for q in general] + [q.id for q in state], {}
    )
    sessions, copies = await _two_copies(db_sessionmaker, exam_session.id)
    try:
        outcomes = await asyncio.gather(
            record_exam_answer(sessions[0], copies[0], 0, 1),
            record_exam_answer(sessions[1], copies[1], 0, 2),
        )
    finally:
        for s in sessions:
            await s.close()

    assert sorted(o.accepted for o in outcomes) == [False, True]
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1


async def test_record_exam_answer_refuses_an_exam_finished_after_it_was_loaded(
    db_session, db_sessionmaker
):
    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    exam_session = await _make_exam_session(
        db_session, user, [q.id for q in general] + [q.id for q in state], {}
    )
    async with db_sessionmaker() as other:
        finished_elsewhere = await other.get(ExamSession, exam_session.id)
        finished_elsewhere.finished_at = datetime.now(tz=UTC)
        await other.commit()

    outcome = await record_exam_answer(db_session, exam_session, 0, 0)

    assert outcome.accepted is False
    assert exam_session.answers == {}
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []


async def test_finalize_exam_scores_an_answer_saved_after_the_session_was_loaded(
    db_session, db_sessionmaker
):
    from backend.core.exam import save_exam_answer

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    exam_session = await _make_exam_session(
        db_session, user, [q.id for q in general] + [q.id for q in state], {}
    )
    async with db_sessionmaker() as other:
        copy = await other.get(ExamSession, exam_session.id)
        assert await save_exam_answer(other, copy, 0, 0)  # correct (correct_index=0)

    result = await finalize_exam(db_session, exam_session, datetime.now(tz=UTC))

    assert result.score == 1


async def test_save_exam_answer_refuses_an_exam_that_expired_after_it_was_loaded(
    db_session, db_sessionmaker
):
    from backend.core.exam import save_exam_answer

    general, state = await _seed_pool(db_session)
    user = await _seed_user(db_session)
    exam_session = await _make_exam_session(
        db_session, user, [q.id for q in general] + [q.id for q in state], {}
    )
    async with db_sessionmaker() as other:
        copy = await other.get(ExamSession, exam_session.id)
        copy.started_at = datetime.now(tz=UTC) - timedelta(minutes=61)
        await other.commit()

    saved = await save_exam_answer(db_session, exam_session, 0, 0)

    assert saved is False
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []
