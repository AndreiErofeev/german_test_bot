"""Exam simulation: real-composition draw, pure scoring, and finalize
(issue #9, design §5/§6).

Unlike practice (issue #5/#7), an exam gives no feedback until it ends, so
all the state needed to resume after a bot restart — the drawn questions and
the answers so far — lives in ``ExamSession`` (the DB), not in memory. The
scoring function itself is pure (no DB, no clock) so it's cheap to TDD.
"""

from __future__ import annotations

import html
import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.i18n import t
from backend.core.models import AdSlot, Attempt, ExamSession, Question
from backend.core.randomization import generate_perm

EXAM_QUESTION_COUNT = 33
EXAM_GENERAL_COUNT = 30
EXAM_STATE_COUNT = 3
EXAM_PASS_MARK = 17
EXAM_DURATION = timedelta(minutes=60)

# "Weakest topics" degrades to a flat missed-question list while
# Question.topic is null for the whole catalog (see MissedQuestion below);
# cap how many we list either way.
MAX_MISSED_LISTED = 10

# Weak-area listing (F6 short-term): truncate the missed question's stem to
# at most this many characters, at a word boundary, before appending the
# scope+number suffix (QA 2026-10-02 #9: 60 cut too much).
WEAK_AREA_TEXT_LIMIT = 100

@dataclass(frozen=True)
class MissedQuestion:
    scope: str
    catalog_number: int
    topic: str | None
    text: str = ""
    # The correct option, shown after a sentence-completion stem ("In
    # Deutschland …"), which alone does not tell the topic (QA 2026-10-02 #9).
    answer: str = ""


@dataclass(frozen=True)
class ExamResult:
    score: int
    passed: bool
    missed: list[MissedQuestion]


async def draw_exam_questions(
    session: AsyncSession, bundesland: str, rng: random.Random | None = None
) -> list[int]:
    """Draw a real-composition exam: 30 random general + 3 random from
    ``bundesland``, without replacement. Deterministic given a seeded ``rng``.
    """
    rng = rng or random.Random()

    general_ids = (
        (await session.execute(select(Question.id).where(Question.scope == "general")))
        .scalars()
        .all()
    )
    state_ids = (
        (await session.execute(select(Question.id).where(Question.scope == bundesland)))
        .scalars()
        .all()
    )

    ids = rng.sample(list(general_ids), EXAM_GENERAL_COUNT) + rng.sample(
        list(state_ids), EXAM_STATE_COUNT
    )
    rng.shuffle(ids)
    return ids


def score_exam(question_correct: dict[int, int], answers: dict) -> int:
    """Count correct answers; an index missing from ``answers`` is wrong.

    ``question_correct`` maps exam index -> correct option index.
    ``answers`` maps (string) exam index -> chosen option index, as stored on
    ``ExamSession.answers`` (JSONB object keys are always strings).
    """
    return sum(
        1
        for index, correct_option in question_correct.items()
        if answers.get(str(index)) == correct_option
    )


def is_expired(exam_session: ExamSession, now: datetime) -> bool:
    return now - exam_session.started_at >= EXAM_DURATION


def needs_finalize(exam_session: ExamSession, now: datetime) -> bool:
    """True when the bot must finalize an in-progress exam before resuming
    it: past its time limit, or already fully answered but not yet marked
    finished. The Mini App API checks only `is_expired`: there a fully
    answered exam stays open until the user submits it (Mini App Submit or
    the bot's last answer).
    """
    return is_expired(exam_session, now) or len(exam_session.answers) >= EXAM_QUESTION_COUNT


async def get_in_progress_session(session: AsyncSession, user_id: int) -> ExamSession | None:
    """The user's in-progress exam (``finished_at IS NULL``), or None.

    Shared by the bot flow (backend.bot.handlers.exam) and the Mini App API
    (backend.api.routes.exam, issue #11) so both resume the same session.
    Both flows only ever leave one open; newest-first is defensive.
    """
    result = await session.execute(
        select(ExamSession)
        .where(ExamSession.user_id == user_id, ExamSession.finished_at.is_(None))
        .order_by(ExamSession.started_at.desc())
    )
    return result.scalars().first()


def exam_option_perm(exam_session: ExamSession, index: int, options: list[str]) -> str:
    """The option order of one exam question, the same on every call.

    Seeded by session id and index, so a reload, Previous/Next or a resume
    never reshuffles the options under the user (no storage needed).
    """
    return generate_perm(options, random.Random(f"exam:{exam_session.id}:{index}"))


def first_unanswered_index(exam_session: ExamSession) -> int:
    for i in range(len(exam_session.question_ids)):
        if str(i) not in exam_session.answers:
            return i
    return len(exam_session.question_ids)  # fully answered but not yet finalized (race)


@dataclass(frozen=True)
class AnswerOutcome:
    """Result of `record_exam_answer`: whether the answer was accepted and
    recorded. `expected_index` is the index the caller was supposed to
    submit (== `first_unanswered_index(exam_session)` at call time); on
    refusal, the API surfaces it in its 409 detail so a confused client can
    resync.
    """

    accepted: bool
    expected_index: int


async def record_exam_answer(
    session: AsyncSession, exam_session: ExamSession, index: int, chosen_index: int
) -> AnswerOutcome:
    """Guard-and-record one exam answer in order, for the bot (issue #1/#12).

    Refuses unless `index` is exactly the next unanswered index and
    `chosen_index` is a valid option (0-3), so neither a stale keyboard tap
    nor a forged/guessed index can overwrite a stored answer or index out of
    range into `question_ids`. Also refuses once the exam is finished (for
    example in the Mini App). On acceptance, stores the answer like
    `save_exam_answer` and commits.

    Locks the session row first (re-reading ``answers``), so two concurrent
    submits are serialized: the second one sees the first one's answer.
    """
    await session.refresh(exam_session, with_for_update=True)
    expected_index = first_unanswered_index(exam_session)
    if (
        exam_session.finished_at is not None  # finished elsewhere after the caller loaded it
        or index != expected_index
        or not (0 <= chosen_index <= 3)
    ):
        return AnswerOutcome(accepted=False, expected_index=expected_index)
    await _store_answer(session, exam_session, index, chosen_index)
    return AnswerOutcome(accepted=True, expected_index=expected_index)


async def save_exam_answer(
    session: AsyncSession, exam_session: ExamSession, index: int, chosen_index: int
) -> bool:
    """Save or replace the answer to any question of the exam, for the Mini App.

    Args:
        exam_session: an unfinished session of the caller.
        index: exam index 0-32, in any order.
        chosen_index: catalog option index 0-3.

    Locks the session row first, like `record_exam_answer`, so concurrent
    submits neither lose an answer nor store two for one index. Returns
    False, and saves nothing, when the exam was finished or ran out of time
    in the meantime.
    """
    await session.refresh(exam_session, with_for_update=True)
    if exam_session.finished_at is not None or is_expired(
        exam_session, datetime.now(tz=UTC)
    ):
        return False
    await _store_answer(session, exam_session, index, chosen_index)
    return True


async def _store_answer(
    session: AsyncSession, exam_session: ExamSession, index: int, chosen_index: int
) -> None:
    """Write `answers[index]` and its one `Attempt(mode="exam")` row, then commit.

    The caller holds the session row lock. A changed answer updates the
    existing Attempt in place (unique per exam session and question).
    """
    question = await session.get(Question, exam_session.question_ids[index])
    answers = dict(exam_session.answers)
    answers[str(index)] = chosen_index
    exam_session.answers = answers  # reassign (not mutate) so SQLAlchemy sees the change
    attempt = await session.scalar(
        select(Attempt).where(
            Attempt.exam_session_id == exam_session.id, Attempt.question_id == question.id
        )
    )
    if attempt is None:
        attempt = Attempt(
            user_id=exam_session.user_id,
            question_id=question.id,
            mode="exam",
            exam_session_id=exam_session.id,
        )
        session.add(attempt)
    attempt.chosen_option = chosen_index
    attempt.is_correct = chosen_index == question.correct_index
    attempt.answered_at = func.now()
    await session.commit()


async def finalize_exam(
    session: AsyncSession, exam_session: ExamSession, now: datetime
) -> ExamResult:
    """Score, persist, and summarize an exam. Safe to call more than once —
    a second call returns the already-computed result unchanged.

    Before scoring, locks the session row and re-reads it, so an answer
    saved meanwhile counts and a concurrent finish scores only once.
    """
    if exam_session.finished_at is None:
        await session.flush()  # keep the caller's pending changes over the re-read
        await session.refresh(exam_session, with_for_update=True)
    questions = (
        (
            await session.execute(
                select(Question).where(Question.id.in_(exam_session.question_ids))
            )
        )
        .scalars()
        .all()
    )
    by_id = {q.id: q for q in questions}

    if exam_session.finished_at is None:
        question_correct = {
            i: by_id[qid].correct_index for i, qid in enumerate(exam_session.question_ids)
        }
        score = score_exam(question_correct, exam_session.answers)
        exam_session.score = score
        exam_session.passed = score >= EXAM_PASS_MARK
        exam_session.finished_at = now
        await session.commit()

    missed: list[MissedQuestion] = []
    for i, qid in enumerate(exam_session.question_ids):
        if len(missed) >= MAX_MISSED_LISTED:
            break
        question = by_id[qid]
        if exam_session.answers.get(str(i)) != question.correct_index:
            missed.append(
                MissedQuestion(
                    scope=question.scope,
                    catalog_number=question.catalog_number,
                    topic=question.topic,
                    text=question.text_de,
                    answer=question.options[question.correct_index],
                )
            )

    return ExamResult(score=exam_session.score, passed=exam_session.passed, missed=missed)


@dataclass(frozen=True)
class ReviewQuestion:
    """One missed question for the post-exam review flow (issue #22):
    wrong-or-unanswered, in the order it appeared in the exam. ``chosen_index``
    is ``None`` when the question timed out unanswered.
    """

    question: Question
    chosen_index: int | None


async def get_missed_review_questions(
    session: AsyncSession, exam_session: ExamSession
) -> list[ReviewQuestion]:
    """The full ordered list of questions missed (wrong OR unanswered) in a
    finished ``exam_session``, for the review flow (issue #22) — shared by
    the API (``GET /api/exam/review``) and the bot's review pagination.

    Unlike ``finalize_exam``'s ``MissedQuestion`` summary (capped, carries
    only scope/catalog_number/topic/text for the weak-areas listing), this
    carries the whole ``Question`` row plus what the user chose, so both
    surfaces can render the actual options and reveal the correct one.
    Uncapped — callers apply their own presentation limits.
    """
    questions = (
        (
            await session.execute(
                select(Question).where(Question.id.in_(exam_session.question_ids))
            )
        )
        .scalars()
        .all()
    )
    by_id = {q.id: q for q in questions}

    missed: list[ReviewQuestion] = []
    for i, qid in enumerate(exam_session.question_ids):
        question = by_id[qid]
        chosen = exam_session.answers.get(str(i))
        if chosen != question.correct_index:
            missed.append(ReviewQuestion(question=question, chosen_index=chosen))
    return missed


def _truncate_question_text(text: str, limit: int = WEAK_AREA_TEXT_LIMIT) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip() + "…"


def _completion_text(stem: str, answer: str, limit: int = WEAK_AREA_TEXT_LIMIT) -> str:
    """A sentence-completion stem ("In Deutschland …") plus its answer. Only
    the stem is cut, from its start at a word boundary, so the answer and the
    words just before the stem's own "…" survive. The last word is always
    kept, so a very long answer can push the line past `limit`.
    """
    budget = limit - len(answer) - 1
    if len(stem) > budget:
        body = stem.removesuffix("…").removesuffix("...").rstrip()
        words = body.split()
        kept = [words.pop()]
        while (
            words
            and words[-1] not in ("…", "...")
            and len("… " + " ".join([words[-1], *kept]) + " …") <= budget
        ):
            kept.insert(0, words.pop())
        stem = "…" + " ".join(kept) + " …"
    return f"{stem} {answer}"


def _format_missed_question(missed: MissedQuestion, ui_lang: str | None) -> str:
    """A single weak-area listing line: the missed question's (truncated,
    HTML-escaped — this feeds the HTML-parse-mode result card) stem, with
    scope+catalog number as a suffix so the question is still identifiable.
    Truncation happens before escaping so a cut mid-entity can't happen.
    The scope "general" is localized; a Bundesland code stays as is.
    """
    scope = t(ui_lang, "scope_general") if missed.scope == "general" else missed.scope
    suffix = f"{scope} #{missed.catalog_number}"
    if missed.text.endswith(("…", "...")) and missed.answer:
        truncated = _completion_text(missed.text, missed.answer)
    else:
        truncated = _truncate_question_text(missed.text)
    if not truncated:
        return f"• {suffix}"
    return f"• {html.escape(truncated)} ({suffix})"


def _weak_area_lines(
    missed: list[MissedQuestion], not_listed: int, ui_lang: str | None
) -> list[str]:
    if not missed:
        return []
    topics = [m.topic for m in missed if m.topic]
    if topics:
        counts: dict[str, int] = {}
        for topic in topics:
            counts[topic] = counts.get(topic, 0) + 1
        summary = ", ".join(f"{topic} ({n})" for topic, n in counts.items())
        return ["", t(ui_lang, "exam_weak_topics_header"), summary]
    # No topic taxonomy in the catalog today (Question.topic is null for all
    # 460 questions) — fall back to listing the missed questions themselves.
    listing = [_format_missed_question(m, ui_lang) for m in missed]
    if not_listed > 0:
        # QA 2026-10-02 #8: say that the list is capped.
        listing.append(t(ui_lang, "exam_missed_more").format(count=not_listed))
    return ["", t(ui_lang, "exam_missed_questions_header"), *listing]


def render_ad_line(ad: AdSlot, ui_lang: str | None) -> str:
    """The ad line under the result card: label, then the text as an HTML link."""
    text = html.escape(ad.text or "")
    if ad.link_url:
        text = f'<a href="{html.escape(ad.link_url)}">{text}</a>'
    return f"🔸 {t(ui_lang, 'ad_label')}: {text}"


def render_result_card(result: ExamResult, ui_lang: str | None, ad: AdSlot | None = None) -> str:
    """Exam result text: score, pass/fail verdict, and weak areas, all
    localized via ``t(ui_lang, ...)``; the question stems quoted in the weak
    areas listing stay German (like the question stems themselves) but are
    HTML-escaped since this is sent under HTML parse mode.

    ``ad`` is the enabled ``exam_result`` ad slot, or None for no ad line.
    """
    lines = [
        t(ui_lang, "exam_score_line").format(score=result.score, total=EXAM_QUESTION_COUNT),
        t(ui_lang, "exam_passed") if result.passed else t(ui_lang, "exam_failed"),
    ]
    # Every question not scored correct is missed; `missed` is capped.
    not_listed = EXAM_QUESTION_COUNT - result.score - len(result.missed)
    lines.extend(_weak_area_lines(result.missed, not_listed, ui_lang))
    if ad is not None:
        lines.append("")
        lines.append(render_ad_line(ad, ui_lang))
    return "\n".join(lines)
