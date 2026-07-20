"""Debug/read endpoint for catalog questions (issue #3 acceptance criterion).

GET /api/questions/{id} returns a single question by primary key, including its
image reference. The full Mini App / bot question flow is built on later issues;
this is the minimal surface to inspect ingested content end to end.

`?lang=` (issue #6) adds a `translation` key sourced from QuestionTranslation:
`{"lang", "text", "options"}` when a row exists for (id, lang), else `null`.

`?lang=` (issue #8) also adds an `explanation` key sourced from Explanation:
`{"lang", "why", "hint"}` when a row exists for (id, lang), else `null`. Unlike
translations, explanations exist for `de` too, so `?lang=de` returns one.

Auth (issue #25): `correct_index` is part of the response body, so this route
is gated behind `Depends(get_current_user)` like every other Mini App route
family (`dashboard.py`, `practice.py`, `exam.py`) rather than left open or
env-gated - #33 adds a second authed catalog-read endpoint
(`GET /api/questions/browse`), and both catalog reads should follow one auth
rule rather than diverging.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.auth import get_current_user
from backend.core.db import get_session
from backend.core.explanations import get_explanation
from backend.core.models import Question, QuestionTranslation, User

router = APIRouter(prefix="/api")


@router.get("/questions/{question_id}")
async def get_question(
    question_id: int,
    lang: str | None = None,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    question = await session.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="question not found")

    translation = None
    explanation = None
    if lang:
        translation = await session.scalar(
            select(QuestionTranslation).where(
                QuestionTranslation.question_id == question_id,
                QuestionTranslation.lang == lang,
            )
        )
        explanation = await get_explanation(session, question_id, lang)

    body = question.as_dict()
    body["translation"] = (
        {"lang": translation.lang, "text": translation.text, "options": translation.options}
        if translation is not None
        else None
    )
    body["explanation"] = (
        {"lang": explanation.lang, "why": explanation.why, "hint": explanation.hint}
        if explanation is not None
        else None
    )
    return body
