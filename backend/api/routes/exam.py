"""POST /api/exam/start, GET /api/exam/state, POST /api/exam/answer,
POST /api/exam/finish (issue #11, part A): Mini App exam lifecycle over REST, mirroring
`backend.bot.handlers.exam`'s resume/ownership/finalize semantics: one
in-progress session (`ExamSession.finished_at is None`) per user, answers
keyed by stringified question index, one `Attempt(mode="exam")` per answered
question, no
SRS update, ownership check on `POST /answer`. `backend.core.exam.is_expired`
(read from the DB) is the sole authority on the 60-minute limit — the
client's countdown is display only.

Unlike the bot's practice loop, exam questions never carry a translation
here either — parity with the bot's exam rendering, which is German-only.

Auth: `Authorization: tma <initData>` (see `backend.api.auth`).

Response JSON (`POST /start`, `GET /state` when active):
```
{
  "active": true,
  "session_id": 7,
  "question_count": 33,
  "expires_at": "2026-07-11T13:00:00+00:00",
  "current_index": 0,           # first unanswered question (32 if all answered)
  "answers": {"4": 1, ...},     # saved answers: exam index -> catalog option
  "questions": [ ... all 33 in exam order, each the same shape as
                 GET /api/practice/next's question fields; the option order
                 is the same on every call (`exam_option_perm`) ... ]
}
```
`POST /start` resumes the user's in-progress session if one exists (409 if
the user has no `bundesland` yet — that's required to draw a fresh exam, and
is checked before looking for an existing session, mirroring the bot's
onboarding gate); an in-progress session found expired is finalized first
and a new one is drawn in its place.

`GET /state` never creates a session. With no in-progress session it returns
```
{"active": false, "last_result": {...} | null}
```
where `last_result` is the structured result of the user's most recent
finished exam (same shape as the `POST /finish` response below; `null` if they
never finished one). An in-progress session found expired is finalized as a
side effect and surfaced the same way — never returned as active. This is
how the client renders the timeout result screen: countdown hits zero or a
410 arrives → `GET /state` → render `last_result`.

`POST /answer` body: `{"session_id", "index", "chosen_index"}` (`index` and
`chosen_index` are both catalog-space 0-32 / 0-3; out of range is 422). A
`session_id` that doesn't exist or isn't the caller's own is 404. A session
that's already finished, or found expired on this call (finalized here as a
side effect, mirroring the bot's on-answer expiry check; the too-late answer
is NOT recorded), is 410. Any index may be answered, in any order; a new
answer replaces that index's stored answer and its one `Attempt` row (see
`backend.core.exam.save_exam_answer`). Answering the last question does not
finish the exam. The response is `{"session_id": 7, "answers": {"0": 2, ...}}`.

`POST /finish` body: `{"session_id"}`. Scores the last saved answer per
question (unanswered = wrong), finishes the exam and returns the result:
```
{"finished": true, "score": 20, "passed": true, "pass_mark": 17,
 "question_count": 33,
 "weakest": [{"scope": "general", "catalog_number": 12, "topic": null}, ...]}
```
404 like `POST /answer`; 410 when the exam is already finished. An expired
exam is finished the same way (its result is returned).

`GET /review` (issue #22): step-through-mistakes for the user's most recent
*finished* exam (same "most recent finished" lookup as `GET /state`'s
`last_result`, in-progress sessions are ignored). 404 when the user has never
finished an exam; a finished exam with a perfect score returns the
empty-shape `{"items": []}` rather than 404. Ordered (exam order), uncapped —
the Mini App renders all of them:
```
{"items": [
  {"question": { ... same QuestionPayload shape as practice/exam, but
                  ALWAYS unshuffled/identity order (study, not quiz) and
                  never carries a translation, same as the rest of exam ... },
   "chosen_index": 2 | null,   # null when the question timed out unanswered
   "correct_index": 0,
   "explanation": {"why": "...", "hint": "..."} | null}
]}
```
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.auth import get_current_user
from backend.api.routes.practice import question_payload
from backend.core.db import get_session
from backend.core.exam import (
    EXAM_DURATION,
    EXAM_PASS_MARK,
    EXAM_QUESTION_COUNT,
    ExamResult,
    draw_exam_questions,
    exam_option_perm,
    finalize_exam,
    first_unanswered_index,
    get_in_progress_session,
    get_missed_review_questions,
    is_expired,
    save_exam_answer,
)
from backend.core.explanations import explanation_lang, get_explanation
from backend.core.models import ExamSession, Question, User
from backend.core.randomization import IDENTITY_PERM

router = APIRouter(prefix="/api/exam")


async def _session_envelope(session: AsyncSession, exam_session: ExamSession) -> dict:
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
    payloads = []
    for index, question_id in enumerate(exam_session.question_ids):
        question = by_id[question_id]
        perm = exam_option_perm(exam_session, index, question.options)
        payloads.append(question_payload(question, None, perm))
    return {
        "active": True,
        "session_id": exam_session.id,
        "question_count": EXAM_QUESTION_COUNT,
        "expires_at": exam_session.started_at + EXAM_DURATION,
        # All answered: stay on the last question.
        "current_index": min(first_unanswered_index(exam_session), EXAM_QUESTION_COUNT - 1),
        "answers": exam_session.answers,
        "questions": payloads,
    }


def _result_payload(result: ExamResult) -> dict:
    return {
        "finished": True,
        "score": result.score,
        "passed": result.passed,
        "pass_mark": EXAM_PASS_MARK,
        "question_count": EXAM_QUESTION_COUNT,
        "weakest": [
            {"scope": m.scope, "catalog_number": m.catalog_number, "topic": m.topic}
            for m in result.missed
        ],
    }


@router.post("/start")
async def start_exam(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.bundesland is None:
        raise HTTPException(status_code=409, detail="bundesland not set")

    now = datetime.now(tz=UTC)
    existing = await get_in_progress_session(session, user.id)
    if existing is not None:
        if is_expired(existing, now):
            await finalize_exam(session, existing, now)
        else:
            return await _session_envelope(session, existing)

    question_ids = await draw_exam_questions(session, user.bundesland)
    exam_session = ExamSession(
        user_id=user.id,
        bundesland=user.bundesland,
        question_ids=question_ids,
        answers={},
        started_at=now,
    )
    session.add(exam_session)
    await session.commit()
    await session.refresh(exam_session)
    return await _session_envelope(session, exam_session)


@router.get("/state")
async def get_exam_state(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    now = datetime.now(tz=UTC)
    existing = await get_in_progress_session(session, user.id)
    if existing is not None:
        if not is_expired(existing, now):
            return await _session_envelope(session, existing)
        # Expired but not yet finalized: finalize here so the timeout result
        # is reachable over REST — the finalized session becomes the most
        # recent finished one below.
        await finalize_exam(session, existing, now)

    last = await session.scalar(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.finished_at.is_not(None))
        .order_by(ExamSession.finished_at.desc())
        .limit(1)
    )
    if last is None:
        return {"active": False, "last_result": None}
    # finalize_exam is idempotent: on an already-finished session it only
    # rebuilds the missed-question summary, never rescoring.
    result = await finalize_exam(session, last, now)
    return {"active": False, "last_result": _result_payload(result)}


class ExamAnswerRequest(BaseModel):
    session_id: int
    index: int = Field(ge=0, le=EXAM_QUESTION_COUNT - 1)
    chosen_index: int = Field(ge=0, le=3)


@router.post("/answer")
async def submit_exam_answer(
    body: ExamAnswerRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    exam_session = await session.get(ExamSession, body.session_id)
    if exam_session is None or exam_session.user_id != user.id:
        raise HTTPException(status_code=404, detail="exam session not found")
    if exam_session.finished_at is not None:
        raise HTTPException(status_code=410, detail="exam already finished")

    now = datetime.now(tz=UTC)
    if is_expired(exam_session, now):
        await finalize_exam(session, exam_session, now)
        raise HTTPException(status_code=410, detail="exam expired")

    if not await save_exam_answer(session, exam_session, body.index, body.chosen_index):
        raise HTTPException(status_code=410, detail="exam already finished")
    return {"session_id": exam_session.id, "answers": exam_session.answers}


class ExamFinishRequest(BaseModel):
    session_id: int


@router.post("/finish")
async def finish_exam(
    body: ExamFinishRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # The row lock waits for an answer still being saved, so the score
    # uses the last saved answer per question.
    exam_session = await session.get(ExamSession, body.session_id, with_for_update=True)
    if exam_session is None or exam_session.user_id != user.id:
        raise HTTPException(status_code=404, detail="exam session not found")
    if exam_session.finished_at is not None:
        raise HTTPException(status_code=410, detail="exam already finished")
    result = await finalize_exam(session, exam_session, datetime.now(tz=UTC))
    return _result_payload(result)


@router.get("/review")
async def get_exam_review(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    last = await session.scalar(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.finished_at.is_not(None))
        .order_by(ExamSession.finished_at.desc())
        .limit(1)
    )
    if last is None:
        raise HTTPException(status_code=404, detail="no finished exam")

    lang = explanation_lang(user)
    items = []
    for missed in await get_missed_review_questions(session, last):
        explanation = await get_explanation(session, missed.question.id, lang)
        items.append(
            {
                # Identity order (study, not quiz) and no translation, same
                # as the rest of exam — question_payload itself is unchanged.
                "question": question_payload(missed.question, None, IDENTITY_PERM),
                "chosen_index": missed.chosen_index,
                "correct_index": missed.question.correct_index,
                "explanation": (
                    {"why": explanation.why, "hint": explanation.hint}
                    if explanation is not None
                    else None
                ),
            }
        )
    return {"items": items}
