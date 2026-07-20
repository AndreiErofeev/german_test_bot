"""POST/DELETE /api/me/marks/{question_id} + GET /api/me/marks (issue #32):
the Mini App's manual mark/unmark/list endpoints over the user-owned
`question_marks` set (backend.core.marks) - a parallel, user-controlled
bookmark, not an input to SRS/practice selection.

Auth: `Authorization: tma <initData>` (see `backend.api.auth`). Marks are
strictly user-scoped: every query/write here is filtered by the authed
user's id, so one user can never see or touch another's marks.

Response JSON (GET /api/me/marks):
```
{"marks": [{"question_id": 42, "catalog_number": 21, "scope": "general", "text_de": "..."}]}
```
Most-recently-marked first.

Response JSON (POST/DELETE /api/me/marks/{question_id}):
```
{"marked": true}   # POST
{"marked": false}  # DELETE
```
POST 404s if `question_id` doesn't exist. Both are idempotent - marking an
already-marked question, or unmarking an already-unmarked one, is not an
error.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.auth import get_current_user
from backend.core.db import get_session
from backend.core.marks import mark_question, unmark_question
from backend.core.models import Question, QuestionMark, User

router = APIRouter(prefix="/api/me/marks")


@router.get("")
async def list_marks_endpoint(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    stmt = (
        select(Question)
        .join(QuestionMark, QuestionMark.question_id == Question.id)
        .where(QuestionMark.user_id == user.id)
        .order_by(QuestionMark.created_at.desc())
    )
    questions = (await session.execute(stmt)).scalars().all()
    return {
        "marks": [
            {
                "question_id": question.id,
                "catalog_number": question.catalog_number,
                "scope": question.scope,
                "text_de": question.text_de,
            }
            for question in questions
        ]
    }


@router.post("/{question_id}")
async def mark_question_endpoint(
    question_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    question = await session.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="question not found")
    await mark_question(session, user.id, question_id)
    await session.commit()
    return {"marked": True}


@router.delete("/{question_id}")
async def unmark_question_endpoint(
    question_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await unmark_question(session, user.id, question_id)
    await session.commit()
    return {"marked": False}
