"""GET /api/practice/next + POST /api/practice/answer (issue #11, part A):
Mini App practice loop over REST, mirroring `backend.bot.handlers.practice`'s
question selection, per-presentation option shuffle (issue #15), and
SRS/Attempt recording so both surfaces share one state — answering here
writes the same `srs_state`/`attempts` rows the bot reads via
`pick_next_question`, and vice versa (see tests/test_practice_api.py).

Auth: `Authorization: tma <initData>` (see `backend.api.auth`).

Response JSON (`GET /api/practice/next`):
```
{
  "question_id": 42,
  "catalog_number": 21,
  "scope": "general",
  "text_de": "...",
  "options": [{"index": 2, "text": "..."}, ...],  # display order; "index" is
                                                    # the CATALOG index (issue
                                                    # #15) - submit that back,
                                                    # not the display position
  "translation": {"text": "...", "options": [{"index": 2, "text": "..."}, ...]} | null,
  "image_url": "/images/general_021.png" | null,
  "marked": false,   # issue #32: whether the authed user has bookmarked this question
  "status": "in_progress",  # not_seen | in_progress | learned
  "streak": 1,              # progress circles: 0-3 green, capped
  "last_wrong": false,      # true = red first circle (last practice answer wrong)
  "show_translations": true,       # the user's flag; the client shows/hides the translation by it
  "translation_lang": "ru" | "none" | ... | null,
  "no_more": false
}
```
Translation is included whenever `translation_lang` is a real language,
whatever `show_translations` says, so the Mini App's practice toggle can show
it on the current card without a refetch; the client gates display on
`show_translations`. (The bot still sends it only when `translations_enabled(user)`.)
Its options carry the same permutation as the
German ones so the two lists stay index-aligned. The mixed source serves
not-due questions when nothing is new or due, so it returns
`{"no_more": true}` (not a 404) only for an empty pool or when every pool
question has 3 practice answers today.

`GET /api/practice/next?source=due` serves only due questions (most overdue
first) and returns `{"no_more": true}` when none is due, or
`{"no_more": true, "capped_today": true}` when the questions still due all have
3 practice answers today.

`GET /api/practice/next?source=saved` serves today's saved round: saved questions
in the user's pool (general + their Bundesland) with no correct practice answer today
(Europe/Berlin day) and under the 3-answer limit, least recently answered first
(never answered first, ties by question id).
It returns `{"no_more": true}` when none is left. Answers are normal practice answers.

`source` defaults to "mixed" (the SRS interleave above) and rejects other values with 422.

`GET /api/practice/due` lists the due set, most overdue first, then the
questions capped today (3 practice answers today; the dashboard's `due_count`
leaves them out):
`{"questions": [{"question_id", "index", "scope", "catalog_number", "text_de", "status",
"streak", "last_wrong", "marked", "capped_today"}]}`; `index`, `status`, `streak` and
`last_wrong` are those of `GET /api/questions/list`.

Request/response JSON (`POST /api/practice/answer`):
```
{"question_id": 42, "chosen_index": 2}                          # request
{"is_correct": false, "correct_index": 0, "explanation": {"why": "...", "hint": "..."} | null,
 "marked": true,   # issue #32 review fix: post-auto-mark state, so the client never has to
                    # re-derive it - see PracticeScreen.tsx's handleSelect
 "status": "in_progress", "streak": 0, "last_wrong": true}   # circles after this answer
```
`chosen_index` is a catalog index (0-3; 422 outside that range). Unlike the
bot's edit-in-place idempotency, there's no dedup here — a duplicate submit
(deliberate re-answer) records its own `Attempt`, same as answering the same
question again via the bot's Next flow.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.auth import get_current_user
from backend.bot.handlers.practice import REAL_TRANSLATION_LANGS
from backend.core.browse import pool_scopes
from backend.core.db import get_session
from backend.core.due import due_queue_stmt
from backend.core.explanations import explanation_lang, get_explanation
from backend.core.marks import apply_auto_mark, is_marked
from backend.core.models import (
    Attempt,
    Question,
    QuestionTranslation,
    User,
)
from backend.core.practice_selection import (
    capped_question_ids,
    pick_next_due_question,
    pick_next_question,
    pick_next_saved_question,
)
from backend.core.question_list import list_questions
from backend.core.randomization import generate_perm, is_placeholder_options
from backend.core.srs import load_progress, record_review

router = APIRouter(prefix="/api/practice")


def question_payload(
    question: Question, translation: QuestionTranslation | None, perm: str
) -> dict:
    """The question fields shared by practice's `next` response and (issue
    #11) the exam routes' nested "question" sub-payload: options in display
    order per `perm`, each entry carrying its catalog index.

    Placeholder ("1".."4") image questions get an empty translated option
    list: their translations are "1".."4" too, which the Mini App would
    otherwise print under each button as "1 / 1" - same rule as the bot's
    `format_question_display`, which drops the translated options for them.
    """
    catalog_indices = [int(digit) for digit in perm]
    options = [{"index": i, "text": question.options[i]} for i in catalog_indices]
    translation_payload = None
    if translation is not None:
        translated_options = (
            []
            if is_placeholder_options(question.options)
            else [{"index": i, "text": translation.options[i]} for i in catalog_indices]
        )
        translation_payload = {"text": translation.text, "options": translated_options}
    return {
        "question_id": question.id,
        "catalog_number": question.catalog_number,
        "scope": question.scope,
        "text_de": question.text_de,
        "options": options,
        "translation": translation_payload,
        "image_url": f"/{question.image_path}" if question.image_path else None,
    }


@router.get("/next")
async def get_next_question(
    source: Literal["mixed", "due", "saved"] = "mixed",
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Serve the next practice question.

    Args:
        source: "mixed" (default) interleaves new and due questions; "due" serves only
            due questions and ends with `no_more` when none is left (`capped_today` when
            the questions still due are all capped today); "saved" serves today's saved
            round (see `pick_next_saved_question`) and ends with `no_more`.
    """
    now = datetime.now(tz=UTC)
    if source == "due":
        question = await pick_next_due_question(session, user.id, user.bundesland, now)
    elif source == "saved":
        question = await pick_next_saved_question(session, user.id, user.bundesland, now)
    else:
        question = await pick_next_question(session, user.id, user.bundesland, now)
    if question is None:
        if source == "due":
            still_due = due_queue_stmt(user.id, pool_scopes(user.bundesland), now).limit(1)
            if await session.scalar(still_due) is not None:
                return {"no_more": True, "capped_today": True}
        return {"no_more": True}

    translation = None
    if user.translation_lang in REAL_TRANSLATION_LANGS:
        translation = await session.scalar(
            select(QuestionTranslation).where(
                QuestionTranslation.question_id == question.id,
                QuestionTranslation.lang == user.translation_lang,
            )
        )
    perm = generate_perm(question.options)
    marked = await is_marked(session, user.id, question.id)
    progress = await load_progress(session, user.id, question.id)
    return {
        **question_payload(question, translation, perm),
        **asdict(progress),
        "marked": marked,
        "show_translations": user.show_translations,
        "translation_lang": user.translation_lang,
        "no_more": False,
    }


@router.get("/due")
async def get_due_questions(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """List the user's due questions as rows of the questions list: most overdue first,
    the questions capped today last.
    """
    now = datetime.now(tz=UTC)
    stmt = due_queue_stmt(user.id, pool_scopes(user.bundesland), now)
    due_ids = [q.id for q in (await session.execute(stmt)).scalars().all()]
    capped = await capped_question_ids(session, user.id, now)
    due_ids.sort(key=lambda question_id: question_id in capped)  # stable: queue order kept
    rows = {row.question_id: row for row in (await list_questions(session, user)).rows}
    return {
        "questions": [
            {
                "question_id": row.question_id,
                "index": row.index,
                "scope": row.scope,
                "catalog_number": row.catalog_number,
                "text_de": row.text_de,
                "status": row.status,
                "streak": row.streak,
                "last_wrong": row.last_wrong,
                "marked": row.marked,
                "capped_today": row.question_id in capped,
            }
            for row in (rows[question_id] for question_id in due_ids)
        ]
    }


class PracticeAnswerRequest(BaseModel):
    question_id: int
    chosen_index: int = Field(ge=0, le=3)


@router.post("/answer")
async def submit_practice_answer(
    body: PracticeAnswerRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    question = await session.get(Question, body.question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="question not found")

    is_correct = body.chosen_index == question.correct_index
    # The open bot question goes stale, so the same served question cannot
    # also be answered there (QA 2026-10-02 #3). Conditional on the value read
    # at request start, so a bot question sent meanwhile stays live.
    await session.execute(
        update(User)
        .where(User.id == user.id, User.practice_message_id == user.practice_message_id)
        .values(practice_message_id=None)
    )
    session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode="practice",
            chosen_option=body.chosen_index,
            is_correct=is_correct,
        )
    )
    await record_review(session, user.id, question.id, is_correct)
    await apply_auto_mark(session, user, question.id, is_correct)
    # Post-auto-mark state, read back so the client has a single source of
    # truth for the mark toggle instead of re-deriving it from is_correct +
    # the user's toggles (review fix for issue #32's PracticeScreen bug).
    marked = await is_marked(session, user.id, question.id)
    progress = await load_progress(session, user.id, question.id)
    await session.commit()

    explanation = await get_explanation(session, question.id, explanation_lang(user))
    return {
        "is_correct": is_correct,
        "correct_index": question.correct_index,
        "explanation": (
            {"why": explanation.why, "hint": explanation.hint} if explanation is not None else None
        ),
        "marked": marked,
        **asdict(progress),
    }
