"""Ad slots: storage, validation and the enable rule (backend.core.ads)."""

from __future__ import annotations

from sqlalchemy import select

from backend.core.models import AdSlot


async def test_ad_slot_row_stores_text_link_image_and_state(db_session):
    db_session.add(
        AdSlot(
            slot="home_banner",
            text="Hello",
            link_url="https://example.com",
            image=b"\x89PNG\r\n\x1a\nrest",
            image_content_type="image/png",
            image_hash="abc",
            enabled=True,
        )
    )
    await db_session.commit()
    db_session.expunge_all()

    row = await db_session.scalar(select(AdSlot).where(AdSlot.slot == "home_banner"))

    assert (row.text, row.link_url, row.image, row.image_content_type, row.enabled) == (
        "Hello",
        "https://example.com",
        b"\x89PNG\r\n\x1a\nrest",
        "image/png",
        True,
    )
    assert row.updated_at is not None
