"""GET /api/me/dashboard: authed Mini App dashboard payload (issue #10,
design §4/§6).

Auth: `Authorization: tma <initData>` (validated in `backend.api.auth`,
resolved to the app `User` via `get_or_create_user`).

Response JSON:
```
{
  "ui_lang": "de" | "en" | "ru" | "tr" | null,   # authed user's UI language
  "readiness": 0.83,          # P(pass) estimate, 0..1 - backend.core.readiness
  "streak_days": 4,           # consecutive Europe/Berlin calendar days with >=1 attempt
  "due_count": 12,            # pool questions due for SRS review, less those capped today
  "pool_size": 310,           # user's pool: 300 general + their Bundesland's
                               # 10 (300 if Bundesland unset)
  "mastery": [
    {"topic": "Grundrechte" | null, "mastery": 0.72, "attempted": 18, "total": 42}
  ],                           # per-topic when Question.topic is set anywhere
                               # in the pool; one entry with topic=null (the
                               # whole pool) while it's unset catalog-wide
  "weakest_questions": [
    {"catalog_number": 5, "scope": "general", "text_de": "Was ist...? (<=80 chars)"}
  ],                           # <=5 pool questions answered wrong at least
                               # once, lowest accuracy first, ties broken by
                               # more lapses
  "has_attempts": false,       # true once the user has ever answered a
                               # question, any mode (issue #20, UX review F7)
                               # - the Mini App's cold-start signal for an
                               # encouraging empty state instead of "0%".
                               # Picked over a zero `mastery[].attempted`
                               # count: mastery is one entry only while
                               # Question.topic is unset catalog-wide (see
                               # backend.core.dashboard) - once topics land
                               # it's several entries, so a dedicated
                               # boolean (from the same query as streak_days)
                               # stays a single direct signal either way.
  "explored_count": 12,        # pool questions with >=1 practice attempt
                               # (the Home "Questions explored" progress bar)
  "bundesland": null,          # the authed user's Bundesland, str | null
                               # (issue #20, UX review F7) - the Mini App
                               # nudges to Settings when this is null. Read
                               # straight off the already-loaded `User` row,
                               # not build_dashboard - no extra query needed.
  "marked_count": 5            # saved questions in the user's pool
                               # (general + their Bundesland): the same set
                               # as the Saved list and source=saved.
  "bg_color": null,            # the Mini App background colour key (see
                               # settings.py), null = Telegram theme; rides
                               # here so the app paints it on first load
  "ads": {                     # ONLY when >=1 Mini App ad slot is enabled;
    "home_banner": {           # absent otherwise. One key per enabled slot:
      "text": "..." | null,    # "home_banner", "practice_banner".
      "link_url": "https://..." | null,
      "image_url": "/api/ads/home_banner/image/<sha256>" | null
    }
  }
}
```
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.auth import get_current_user
from backend.core.ads import MINIAPP_SLOTS, image_url, load_enabled_ads
from backend.core.browse import pool_scopes
from backend.core.dashboard import build_dashboard
from backend.core.db import get_session
from backend.core.models import Question, QuestionMark, User

router = APIRouter(prefix="/api")


@router.get("/me/dashboard")
async def get_dashboard(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    dashboard = await build_dashboard(session, user)
    marked_count = await session.scalar(
        select(func.count())
        .select_from(QuestionMark)
        .join(Question, Question.id == QuestionMark.question_id)
        .where(QuestionMark.user_id == user.id, Question.scope.in_(pool_scopes(user.bundesland)))
    )
    body = {
        "ui_lang": user.ui_lang,
        "readiness": dashboard.readiness,
        "streak_days": dashboard.streak_days,
        "due_count": dashboard.due_count,
        "pool_size": dashboard.pool_size,
        "mastery": [
            {
                "topic": entry.topic,
                "mastery": entry.mastery,
                "attempted": entry.attempted,
                "total": entry.total,
            }
            for entry in dashboard.mastery
        ],
        "weakest_questions": [
            {
                "catalog_number": w.catalog_number,
                "scope": w.scope,
                "text_de": w.text_de,
            }
            for w in dashboard.weakest_questions
        ],
        "has_attempts": dashboard.has_attempts,
        "explored_count": dashboard.explored_count,
        "bundesland": user.bundesland,
        "marked_count": marked_count or 0,
        "bg_color": user.bg_color,
    }
    enabled = await load_enabled_ads(session)
    banners = {
        slot: {"text": ad.text, "link_url": ad.link_url, "image_url": image_url(ad)}
        for slot, ad in enabled.items()
        if slot in MINIAPP_SLOTS
    }
    if banners:
        body["ads"] = banners
    return body
