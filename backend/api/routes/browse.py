"""GET /api/questions/browse?index=N (issue #33): the browsable full-catalog
read - the market leader's primary study mode (`Alle Fragen (310)`,
`<vorherige — N von TOTAL — nächste>`). Position-addressed over a STABLE,
deterministic order (never `func.random()`): the user's pool - general
questions by catalog_number, then their Bundesland's 10 by catalog_number -
same pool as `backend.core.practice_selection.pick_next_question`, but
ordered rather than SRS-selected (see `backend.core.browse`). Reuses
`question_payload` (`backend.api.routes.practice`) for the question body so
the display permutation and translation alignment stay consistent with
practice, and includes the user's last practice `Attempt` on that question (exam
answers stay separate) so the client can restore red/green/grey answer state - both `chosen_index`
and `correct_index` are `null` for a question the user has never answered
(never leaking the answer before they've tried it).

Answering while browsing is NOT a separate write path (owner decision, issue
#33 ticket): the client calls the existing `POST /api/practice/answer`
unchanged, so both surfaces keep writing the one shared Attempt/SrsState
rows - see that route's docstring for the standing principle.

Auth: `Authorization: tma <initData>` (see `backend.api.auth`), same rule as
`GET /api/questions/{id}` (issue #25) - both are authed catalog-read
surfaces.

Response JSON:
```
{
  "question_id": 42, "catalog_number": 21, "scope": "general", "text_de": "...",
  "options": [{"index": 2, "text": "..."}, ...], "translation": {...} | null,
  "image_url": "..." | null,
  "marked": false,          # issue #32
  "status": "learned", "streak": 3, "last_wrong": false,  # progress circles, as in practice
  "index": 55, "total": 310,
  "chosen_index": 2 | null, # last practice Attempt.chosen_option, or null if never practised
  "correct_index": 0 | null # only set alongside chosen_index - null (not leaked) when untouched
}
```
`index` outside `[1, total]` -> 404 (not a clamp). Non-integer/missing
`index` -> 422 (FastAPI's own query-param validation).
"""

from __future__ import annotations

import random
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.auth import get_current_user
from backend.api.routes.practice import question_payload
from backend.bot.handlers.practice import translations_enabled
from backend.core.browse import browse_pool_total, question_at_position
from backend.core.db import get_session
from backend.core.marks import is_marked
from backend.core.models import Attempt, QuestionTranslation, User
from backend.core.question_list import ListFilter, list_questions
from backend.core.randomization import generate_perm
from backend.core.srs import load_progress

router = APIRouter(prefix="/api/questions")


@router.get("/list")
async def list_pool_questions(
    filter: ListFilter = "all",
    q: str = Query("", max_length=100),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """The Questions tab: the user's pool in browse order with a status per
    row. `filter` is all, unseen or seen; `q` searches the catalog number or
    the German text (see `backend.core.question_list`). `counts` always
    covers the whole pool, so the filter pills do not change with the search.
    `index` is the row's browse position, for `GET /browse?index=`.
    """
    result = await list_questions(session, user, filter, q)
    return {"rows": [asdict(row) for row in result.rows], "counts": result.counts}


@router.get("/browse")
async def browse_question(
    index: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    total = await browse_pool_total(session, user.bundesland)
    if index < 1 or index > total:
        raise HTTPException(status_code=404, detail="index out of range")

    question = await question_at_position(session, user.bundesland, index)
    if question is None:  # pragma: no cover - unreachable given the bounds check above
        raise HTTPException(status_code=404, detail="index out of range")

    translation = None
    if translations_enabled(user):
        translation = await session.scalar(
            select(QuestionTranslation).where(
                QuestionTranslation.question_id == question.id,
                QuestionTranslation.lang == user.translation_lang,
            )
        )
    # Stable per user and question, so paging back does not reshuffle the
    # options (QA 2026-10-02 #17). Practice still shuffles per presentation.
    perm = generate_perm(question.options, random.Random(f"{user.id}:{question.id}"))
    marked = await is_marked(session, user.id, question.id)
    progress = await load_progress(session, user.id, question.id)

    last_attempt = await session.scalar(
        select(Attempt)
        .where(
            Attempt.user_id == user.id,
            Attempt.question_id == question.id,
            Attempt.mode == "practice",
        )
        .order_by(Attempt.id.desc())
        .limit(1)
    )
    chosen_index = last_attempt.chosen_option if last_attempt is not None else None
    correct_index = question.correct_index if last_attempt is not None else None

    return {
        **question_payload(question, translation, perm),
        **asdict(progress),
        "marked": marked,
        "index": index,
        "total": total,
        "chosen_index": chosen_index,
        "correct_index": correct_index,
    }
