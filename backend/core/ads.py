"""Ad slots set by the owner in the admin menu (see backend.core.models.AdSlot).

A slot shows to users only while it is enabled, and it can be enabled only
while it has content: text or, for a Mini App slot, an image. No row = off.
Each setter validates its input, raises ``AdInputError`` with a reason for
the admin on bad input, and commits.
"""

from __future__ import annotations

import hashlib
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from backend.core.models import AdSlot

HOME_BANNER = "home_banner"
PRACTICE_BANNER = "practice_banner"
EXAM_RESULT = "exam_result"
SLOTS = (HOME_BANNER, PRACTICE_BANNER, EXAM_RESULT)
# Slots shown in the Mini App; only these can have an image.
MINIAPP_SLOTS = (HOME_BANNER, PRACTICE_BANNER)

# Characters. A banner is one or two short lines on a phone; the exam line
# sits under the result card, so it may be a little longer.
TEXT_LIMITS = {HOME_BANNER: 120, PRACTICE_BANNER: 120, EXAM_RESULT: 200}
# Keeps a banner preview caption under Telegram's 1024-character limit.
MAX_LINK_LENGTH = 500
MAX_IMAGE_BYTES = 1024 * 1024


class AdInputError(ValueError):
    """Bad admin input; the message is the reason shown to the admin."""


def has_content(ad: AdSlot | None) -> bool:
    """True when the slot has text or an image."""
    return ad is not None and bool(ad.text or ad.image)


def image_url(ad: AdSlot) -> str | None:
    """Public URL of the slot's image; a new image gets a new URL."""
    if ad.image_hash is None:
        return None
    return f"/api/ads/{ad.slot}/image/{ad.image_hash}"


def image_content_type(data: bytes) -> str | None:
    """The image type from its magic bytes: JPEG, PNG or WebP, else None."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def check_image_size(size: int) -> None:
    """Refuse an image over MAX_IMAGE_BYTES; the caller may check before a download."""
    if size > MAX_IMAGE_BYTES:
        raise AdInputError(
            f"The image is {size // 1024} KB; the limit is {MAX_IMAGE_BYTES // 1024} KB."
        )


def _check_slot(slot: str) -> None:
    if slot not in SLOTS:
        raise ValueError(f"unknown ad slot: {slot!r}")


async def load_slot(session: AsyncSession, slot: str) -> AdSlot | None:
    """The slot's row, or None when it was never set."""
    _check_slot(slot)
    return await session.get(AdSlot, slot, populate_existing=True)


async def load_enabled_ads(session: AsyncSession) -> dict[str, AdSlot]:
    """The enabled slots, by slot name; empty when none is enabled.

    The image bytes are not loaded (``image_url`` needs only the hash).
    """
    rows = await session.scalars(
        select(AdSlot)
        .where(AdSlot.enabled.is_(True))
        .options(defer(AdSlot.image, raiseload=True))
        .execution_options(populate_existing=True)
    )
    return {ad.slot: ad for ad in rows}


async def _row(session: AsyncSession, slot: str) -> AdSlot:
    """The slot's row, inserted first if missing; safe when two taps race."""
    _check_slot(slot)
    await session.execute(
        insert(AdSlot).values(slot=slot).on_conflict_do_nothing(index_elements=[AdSlot.slot])
    )
    return await load_slot(session, slot)


async def set_text(session: AsyncSession, slot: str, text: str) -> AdSlot:
    """Set the slot's text (stripped); refuse empty text or text over the limit."""
    _check_slot(slot)
    text = text.strip()
    limit = TEXT_LIMITS[slot]
    if not text:
        raise AdInputError("The text is empty.")
    if len(text) > limit:
        raise AdInputError(f"The text has {len(text)} characters; the limit is {limit}.")
    ad = await _row(session, slot)
    ad.text = text
    await session.commit()
    return ad


async def set_link(session: AsyncSession, slot: str, link: str | None) -> AdSlot:
    """Set the slot's link (https only), or remove it with None."""
    if link is not None:
        link = link.strip()
        try:
            parts = urlsplit(link)
            valid = parts.scheme == "https" and bool(parts.hostname)
        except ValueError:
            valid = False
        if not valid or any(c.isspace() for c in link):
            raise AdInputError("The link must be a full https:// URL with no spaces.")
        if len(link) > MAX_LINK_LENGTH:
            raise AdInputError(f"The link is longer than {MAX_LINK_LENGTH} characters.")
    ad = await _row(session, slot)
    ad.link_url = link
    await session.commit()
    return ad


async def set_image(session: AsyncSession, slot: str, data: bytes) -> AdSlot:
    """Store a JPEG, PNG or WebP image (at most MAX_IMAGE_BYTES) for a Mini App slot."""
    _check_slot(slot)
    if slot not in MINIAPP_SLOTS:
        raise AdInputError("Only the Mini App slots can have an image.")
    content_type = image_content_type(data)
    if content_type is None:
        raise AdInputError("The image must be a JPEG, PNG or WebP file.")
    check_image_size(len(data))
    ad = await _row(session, slot)
    ad.image = data
    ad.image_content_type = content_type
    ad.image_hash = hashlib.sha256(data).hexdigest()
    await session.commit()
    return ad


async def remove_image(session: AsyncSession, slot: str) -> AdSlot | None:
    """Remove the image; refuse when it is the only content of an enabled slot."""
    ad = await load_slot(session, slot)
    if ad is None:
        return None
    if ad.enabled and not ad.text:
        raise AdInputError("The image is the only content of this enabled slot. Disable it first.")
    ad.image = ad.image_content_type = ad.image_hash = None
    await session.commit()
    return ad


async def set_enabled(session: AsyncSession, slot: str, enabled: bool) -> AdSlot | None:
    """Switch the slot on or off; a slot with no content cannot be switched on."""
    ad = await load_slot(session, slot)
    if ad is None and not enabled:
        return None
    if enabled and not has_content(ad):
        what = "text or image" if slot in MINIAPP_SLOTS else "text"
        raise AdInputError(f"This slot has no {what} yet, so it cannot be enabled.")
    ad.enabled = enabled
    await session.commit()
    return ad


async def clear_slot(session: AsyncSession, slot: str) -> AdSlot | None:
    """Remove text, link and image, and switch the slot off."""
    ad = await load_slot(session, slot)
    if ad is None:
        return None
    ad.text = ad.link_url = ad.image = ad.image_content_type = ad.image_hash = None
    ad.enabled = False
    await session.commit()
    return ad
