"""POST /api/exam/start, GET /api/exam/state, POST /api/exam/answer (issue
#11, part A): Mini App exam lifecycle over REST, mirroring
`backend.bot.handlers.exam`'s resume/ownership/finalize semantics: one
in-progress session (`ExamSession.finished_at is None`) per user, answers
keyed by stringified question index, `Attempt(mode="exam")` per answer, no
SRS update, ownership check on `POST /answer`. `backend.core.exam.is_expired`
(read from the DB) is the sole authority on the 60-minute limit — the
client's countdown is display only.

Unlike the bot's practice loop, exam questions never carry a translation
here either — parity with the bot's exam rendering, which is German-only.

Auth: `Authorization: tma <initData>` (see `backend.api.auth`).

Response JSON (`POST /start`, `GET /state` when active, and the "advance"
case of `POST /answer`):
```
{
  "active": true,
  "session_id": 7,
  "question_count": 33,
  "expires_at": "2026-07-11T13:00:00+00:00",
  "current_index": 0,
  "question": { ... same shape as GET /api/practice/next's question fields,
                 fresh shuffle each time ... }
}
```
`POST /start` resumes the user's in-progress session if one exists (409 if
the user has no `bundesland` yet — that's required to draw a fresh exam, and
is checked before looking for an existing session, mirroring the bot's
onboarding gate); an in-progress session found expired (or, defensively,
already fully answered) is finalized first and a new one is drawn in its
place.

`GET /state` never creates a session. With no in-progress session it returns
```
{"active": false, "last_result": {...} | null}
```
where `last_result` is the structured result of the user's most recent
finished exam (same shape as the 33rd-answer response below; `null` if they
never finished one). An in-progress session found expired is finalized as a
side effect and surfaced the same way — never returned as active. This is
how the client renders the timeout result screen: countdown hits zero or a
410 arrives → `GET /state` → render `last_result`.

`POST /answer` body: `{"session_id", "index", "chosen_index"}` (`index` and
`chosen_index` are both catalog-space 0-32 / 0-3; out of range is 422). A
`session_id` that doesn't exist or isn't the caller's own is 404. A session
that's already finished, or found expired on this call (finalized here as a
side effect, mirroring the bot's on-answer expiry check; the too-late answer
is NOT recorded), is 410. Answers must arrive strictly in order: `index`
must equal the first unanswered index, otherwise 409 with
`{"detail": {"message": "index mismatch", "expected_index": N}}` and nothing
recorded — a duplicate submit can neither overwrite a stored answer nor
create a second Attempt row. On the final (33rd) answer the exam finalizes
and the response is instead:
```
{"finished": true, "score": 20, "passed": true, "pass_mark": 17,
 "weakest": [{"scope": "general", "catalog_number": 12, "topic": null}, ...]}
```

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
    finalize_exam,
    first_unanswered_index,
    get_in_progress_session,
    get_missed_review_questions,
    is_expired,
)
from backend.core.explanations import explanation_lang, get_explanation
from backend.core.models import Attempt, ExamSession, Question, User
from backend.core.randomization import IDENTITY_PERM, generate_perm

router = APIRouter(prefix="/api/exam")


async def _session_envelope(session: AsyncSession, exam_session: ExamSession, index: int) -> dict:
    question = await session.get(Question, exam_session.question_ids[index])
    perm = generate_perm(question.options)
    return {
        "active": True,
        "session_id": exam_session.id,
        "question_count": EXAM_QUESTION_COUNT,
        "expires_at": exam_session.started_at + EXAM_DURATION,
        "current_index": index,
        "question": question_payload(question, None, perm),
    }


def _result_payload(result: ExamResult) -> dict:
    return {
        "finished": True,
        "score": result.score,
        "passed": result.passed,
        "pass_mark": EXAM_PASS_MARK,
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
        if is_expired(existing, now) or len(existing.answers) >= EXAM_QUESTION_COUNT:
            await finalize_exam(session, existing, now)
        else:
            return await _session_envelope(session, existing, first_unanswered_index(existing))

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
    return await _session_envelope(session, exam_session, 0)


@router.get("/state")
async def get_exam_state(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    now = datetime.now(tz=UTC)
    existing = await get_in_progress_session(session, user.id)
    if existing is not None:
        if not (is_expired(existing, now) or len(existing.answers) >= EXAM_QUESTION_COUNT):
            return await _session_envelope(session, existing, first_unanswered_index(existing))
        # Expired (or defensively, fully answered) but not yet finalized:
        # finalize here so the timeout result is reachable over REST — the
        # finalized session becomes the most recent finished one below.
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

    # Answers must arrive strictly in order: a retry of an already-answered
    # index (or a stale/skipping client) must neither overwrite the stored
    # answer nor record a duplicate Attempt. The detail carries the expected
    # index so a confused client can resync.
    expected_index = first_unanswered_index(exam_session)
    if body.index != expected_index:
        raise HTTPException(
            status_code=409,
            detail={"message": "index mismatch", "expected_index": expected_index},
        )

    question = await session.get(Question, exam_session.question_ids[body.index])
    is_correct = body.chosen_index == question.correct_index
    answers = dict(exam_session.answers)
    answers[str(body.index)] = body.chosen_index
    exam_session.answers = answers  # reassign (not mutate) so SQLAlchemy sees the change
    session.add(
        Attempt(
            user_id=exam_session.user_id,
            question_id=question.id,
            mode="exam",
            chosen_option=body.chosen_index,
            is_correct=is_correct,
        )
    )
    await session.commit()

    next_index = first_unanswered_index(exam_session)
    if next_index >= EXAM_QUESTION_COUNT:
        result = await finalize_exam(session, exam_session, now)
        return _result_payload(result)
    return await _session_envelope(session, exam_session, next_index)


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
