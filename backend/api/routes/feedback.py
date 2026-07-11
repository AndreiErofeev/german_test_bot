"""POST /api/feedback (issue #12, design §5): authed Mini App feedback form.

Auth: `Authorization: tma <initData>` (see `backend.api.auth`). Shares the
same store-then-post semantics as the bot's `/feedback` (see
`backend.core.feedback.submit_feedback`): the DB row is committed first, and
the admin-group post is best-effort (failure is logged, never loses the
row). `context` is a short client-supplied string naming the screen the
user submitted from (e.g. "miniapp:dashboard").

Request/response JSON:
```
{"text": "...", "context": "miniapp:dashboard"}   # request; context optional
{"ok": true}                                       # response
```
`text` must be non-empty (after trimming) and <=2000 chars (422 otherwise);
`context` is capped at 100 chars (422 if longer).
"""

from __future__ import annotations

from aiogram.utils.web_app import WebAppUser
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.auth import get_current_telegram_user, get_current_user
from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.feedback import submit_feedback
from backend.core.models import User

router = APIRouter(prefix="/api")


class FeedbackRequest(BaseModel):
    text: str = Field(max_length=2000)
    context: str | None = Field(default=None, max_length=100)

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("text must not be empty")
        return stripped


@router.post("/feedback")
async def submit_feedback_endpoint(
    body: FeedbackRequest,
    request: Request,
    user: User = Depends(get_current_user),
    tg_user: WebAppUser = Depends(get_current_telegram_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    settings = get_settings()
    # Only set once the real lifespan has run (see backend.api.main); tests
    # that build the app without it never touch app.state.bot at all.
    bot = getattr(request.app.state, "bot", None)

    await submit_feedback(
        session,
        bot=bot,
        feedback_chat_id=settings.feedback_chat_id,
        user=user,
        first_name=tg_user.first_name,
        username=tg_user.username,
        context=body.context,
        text=body.text,
    )
    return {"ok": True}
