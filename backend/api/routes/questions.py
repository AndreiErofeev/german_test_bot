"""Debug/read endpoint for catalog questions (issue #3 acceptance criterion).

GET /api/questions/{id} returns a single question by primary key, including its
image reference. The full Mini App / bot question flow is built on later issues;
this is the minimal surface to inspect ingested content end to end.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_session
from backend.core.models import Question

router = APIRouter(prefix="/api")


@router.get("/questions/{question_id}")
async def get_question(question_id: int, session: AsyncSession = Depends(get_session)) -> dict:
    question = await session.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="question not found")
    return question.as_dict()
