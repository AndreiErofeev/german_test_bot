"""GET/PATCH /api/me/settings (issue #16, design §6): the Mini App settings
screen. Reads/writes the same `users` row the bot reads, so a change here
changes what the bot serves next (`translation_lang`/`bundesland`) and what
`backend.core.reminders.due_for_reminder` picks up (`reminder_time`) - see
tests/test_settings_api.py for the cross-surface proof.

Auth: `Authorization: tma <initData>` (see `backend.api.auth`).

Response JSON (GET, and PATCH's updated echo):
```
{
  "ui_lang": "de" | "en" | "ru" | "tr" | null,
  "translation_lang": "en" | "ru" | "tr" | "none" | null,
  "show_translations": true,
  "bundesland": "BW" | ... | null,
  "reminder_time": "07:00" | null,           # HH:MM, Europe/Berlin wall-clock
  "reminder_hour_choices": [7, 8, 12, 18, 20, 21],
  "auto_mark_wrong": true,                    # save a wrong answer, default on
  "auto_unmark_learned": true,               # unsave a Learned question, default on
  "bg_color": "cream" | "mint" | ... | "graphite" | null  # BG_COLORS; null = theme default
}
```
`reminder_hour_choices` mirrors `backend.core.reminders.REMINDER_HOUR_CHOICES`
so the client renders exactly the set of times PATCH will accept, without
duplicating the preset list. All fields are `null`/default until the
matching onboarding step (issue #5) has run.

Request JSON (PATCH): any subset of `ui_lang`, `translation_lang`,
`show_translations`, `bundesland`, `reminder_time`, `auto_mark_wrong`,
`auto_unmark_learned`, `bg_color`; omitted fields are left unchanged.
Whitelist-validated server-side (422 on an unrecognized language/Bundesland
code, a non-bool `show_translations`/`auto_mark_wrong`/`auto_unmark_learned`,
an unknown `bg_color` (`null` resets it to the default), or a `reminder_time`
that isn't one of the preset hours or `null` to opt out). `ui_lang`/`translation_lang`/
`bundesland` cannot be cleared back to
`null` via this endpoint (only onboarding leaves them unset) - an explicit
`null` for those three is rejected the same as an unrecognized value.
"""

from __future__ import annotations

from datetime import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.auth import get_current_user
from backend.bot.keyboards import TRANSLATION_LANG_CODES
from backend.core.bundesland import BUNDESLAENDER
from backend.core.db import get_session
from backend.core.i18n import UI_LANG_LABELS
from backend.core.models import User
from backend.core.reminders import REMINDER_HOUR_CHOICES, set_reminder_time

router = APIRouter(prefix="/api")

TRANSLATION_LANG_VALUES = {*TRANSLATION_LANG_CODES, "none"}

# Mini App background colour keys; the client maps each to a light and a dark
# shade. NULL (not a key) = the Telegram theme background.
BG_COLORS = {"cream", "mint", "sky", "lavender", "rose", "graphite"}


def _settings_payload(user: User) -> dict:
    return {
        "ui_lang": user.ui_lang,
        "translation_lang": user.translation_lang,
        "show_translations": user.show_translations,
        "bundesland": user.bundesland,
        "reminder_time": user.reminder_time.strftime("%H:%M") if user.reminder_time else None,
        "reminder_hour_choices": REMINDER_HOUR_CHOICES,
        "auto_mark_wrong": user.auto_mark_wrong,
        "auto_unmark_learned": user.auto_unmark_learned,
        "bg_color": user.bg_color,
    }


@router.get("/me/settings")
async def get_settings_endpoint(user: User = Depends(get_current_user)) -> dict:
    return _settings_payload(user)


class SettingsPatchRequest(BaseModel):
    ui_lang: str | None = None
    translation_lang: str | None = None
    show_translations: bool | None = None
    bundesland: str | None = None
    reminder_time: str | None = None
    auto_mark_wrong: bool | None = None
    auto_unmark_learned: bool | None = None
    bg_color: str | None = None


def _parse_reminder_time(value: str | None) -> time | None:
    """`value` is `None` (opt out) or an "HH:MM" preset hour (controller
    resolution #4 of issue #13: no free-text time parsing) - reuses
    REMINDER_HOUR_CHOICES rather than duplicating the preset list.
    """
    if value is None:
        return None
    parts = value.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise HTTPException(status_code=422, detail="invalid reminder_time")
    hour, minute = int(parts[0]), int(parts[1])
    if minute != 0 or hour not in REMINDER_HOUR_CHOICES:
        raise HTTPException(status_code=422, detail="invalid reminder_time")
    return time(hour=hour, minute=0)


@router.patch("/me/settings")
async def patch_settings_endpoint(
    body: SettingsPatchRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    updates = body.model_dump(exclude_unset=True)

    # Validate every provided field before writing anything.
    if "ui_lang" in updates and updates["ui_lang"] not in UI_LANG_LABELS:
        raise HTTPException(status_code=422, detail="invalid ui_lang")
    if "translation_lang" in updates and updates["translation_lang"] not in TRANSLATION_LANG_VALUES:
        raise HTTPException(status_code=422, detail="invalid translation_lang")
    if "bundesland" in updates and updates["bundesland"] not in BUNDESLAENDER:
        raise HTTPException(status_code=422, detail="invalid bundesland")
    if "show_translations" in updates and not isinstance(updates["show_translations"], bool):
        raise HTTPException(status_code=422, detail="invalid show_translations")
    if "auto_mark_wrong" in updates and not isinstance(updates["auto_mark_wrong"], bool):
        raise HTTPException(status_code=422, detail="invalid auto_mark_wrong")
    if "auto_unmark_learned" in updates and not isinstance(updates["auto_unmark_learned"], bool):
        raise HTTPException(status_code=422, detail="invalid auto_unmark_learned")
    bg_color = updates.get("bg_color")
    if bg_color is not None and bg_color not in BG_COLORS:
        raise HTTPException(status_code=422, detail="invalid bg_color")
    reminder_time = None
    if "reminder_time" in updates:
        reminder_time = _parse_reminder_time(updates["reminder_time"])

    if "ui_lang" in updates:
        user.ui_lang = updates["ui_lang"]
    if "translation_lang" in updates:
        user.translation_lang = updates["translation_lang"]
    if "show_translations" in updates:
        user.show_translations = updates["show_translations"]
    if "bundesland" in updates:
        user.bundesland = updates["bundesland"]
    if "auto_mark_wrong" in updates:
        user.auto_mark_wrong = updates["auto_mark_wrong"]
    if "auto_unmark_learned" in updates:
        user.auto_unmark_learned = updates["auto_unmark_learned"]
    if "bg_color" in updates:
        user.bg_color = updates["bg_color"]
    if "reminder_time" in updates:
        # commits on its own (backend.core.reminders, issue #13's helper,
        # reused rather than duplicating the `user.reminder_time = ...`
        # assignment here).
        await set_reminder_time(session, user, reminder_time)

    await session.commit()
    return _settings_payload(user)
