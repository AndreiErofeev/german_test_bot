"""Ad slots: storage, validation and the enable rule (backend.core.ads)."""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import func, insert, inspect, select
from sqlalchemy.exc import InvalidRequestError

from backend.core import ads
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


# --- core: backend.core.ads ----------------------------------------------------

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 32
GIF = b"GIF89a" + b"\x00" * 32


async def test_no_rows_means_no_enabled_ads(db_session):
    assert await ads.load_enabled_ads(db_session) == {}


async def test_only_enabled_slots_are_loaded(db_session):
    await ads.set_text(db_session, "home_banner", "Home ad")
    await ads.set_text(db_session, "practice_banner", "Practice ad")
    await ads.set_text(db_session, "exam_result", "Exam ad")
    await ads.set_enabled(db_session, "home_banner", True)
    await ads.set_enabled(db_session, "exam_result", True)

    enabled = await ads.load_enabled_ads(db_session)

    assert {slot: ad.text for slot, ad in enabled.items()} == {
        "home_banner": "Home ad",
        "exam_result": "Exam ad",
    }


async def test_slot_with_no_content_cannot_be_enabled(db_session):
    await ads.set_link(db_session, "home_banner", "https://example.com")

    with pytest.raises(ads.AdInputError, match="no text or image"):
        await ads.set_enabled(db_session, "home_banner", True)
    with pytest.raises(ads.AdInputError, match="no text"):
        await ads.set_enabled(db_session, "exam_result", True)
    assert await ads.load_enabled_ads(db_session) == {}


async def test_image_alone_is_content_for_a_banner(db_session):
    await ads.set_image(db_session, "practice_banner", PNG)
    await ads.set_enabled(db_session, "practice_banner", True)

    enabled = await ads.load_enabled_ads(db_session)

    assert set(enabled) == {"practice_banner"}
    assert enabled["practice_banner"].image_content_type == "image/png"


@pytest.mark.parametrize(
    ("slot", "limit"), [("home_banner", 120), ("practice_banner", 120), ("exam_result", 200)]
)
async def test_text_over_the_slot_limit_is_refused(db_session, slot, limit):
    await ads.set_text(db_session, slot, "x" * limit)

    with pytest.raises(ads.AdInputError, match=f"limit is {limit}"):
        await ads.set_text(db_session, slot, "x" * (limit + 1))
    assert (await ads.load_slot(db_session, slot)).text == "x" * limit


async def test_empty_text_is_refused(db_session):
    with pytest.raises(ads.AdInputError, match="empty"):
        await ads.set_text(db_session, "home_banner", "   ")


@pytest.mark.parametrize(
    "link",
    [
        "http://example.com",
        "ftp://example.com",
        "example.com",
        "https://",
        "https://exa mple.com",
        "javascript:alert(1)",
        "https://[abc",
    ],
)
async def test_non_https_link_is_refused(db_session, link):
    with pytest.raises(ads.AdInputError, match="https"):
        await ads.set_link(db_session, "home_banner", link)


async def test_https_link_is_stored_and_can_be_removed(db_session):
    await ads.set_link(db_session, "exam_result", "https://example.com/offer?a=1&b=2")
    assert (await ads.load_slot(db_session, "exam_result")).link_url == (
        "https://example.com/offer?a=1&b=2"
    )

    await ads.set_link(db_session, "exam_result", None)
    assert (await ads.load_slot(db_session, "exam_result")).link_url is None


@pytest.mark.parametrize(
    ("data", "content_type"), [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")]
)
async def test_jpeg_png_webp_images_are_stored_with_type_and_hash(db_session, data, content_type):
    await ads.set_image(db_session, "home_banner", data)

    ad = await ads.load_slot(db_session, "home_banner")
    assert (ad.image, ad.image_content_type) == (data, content_type)
    assert len(ad.image_hash) == 64


async def test_changed_image_gets_a_new_hash(db_session):
    await ads.set_image(db_session, "home_banner", PNG)
    first = (await ads.load_slot(db_session, "home_banner")).image_hash
    await ads.set_image(db_session, "home_banner", JPEG)

    assert (await ads.load_slot(db_session, "home_banner")).image_hash != first


@pytest.mark.parametrize("data", [GIF, b"%PDF-1.4 not an image", b""])
async def test_wrong_image_type_is_refused(db_session, data):
    with pytest.raises(ads.AdInputError, match="JPEG, PNG or WebP"):
        await ads.set_image(db_session, "home_banner", data)


async def test_too_big_image_is_refused(db_session):
    ok = PNG + b"\x00" * (ads.MAX_IMAGE_BYTES - len(PNG))
    await ads.set_image(db_session, "home_banner", ok)

    with pytest.raises(ads.AdInputError, match="limit is 1024 KB"):
        await ads.set_image(db_session, "home_banner", ok + b"\x00")


async def test_exam_result_slot_takes_no_image(db_session):
    with pytest.raises(ads.AdInputError, match="Mini App"):
        await ads.set_image(db_session, "exam_result", PNG)


async def test_removing_the_only_content_of_an_enabled_slot_is_refused(db_session):
    await ads.set_image(db_session, "home_banner", PNG)
    await ads.set_enabled(db_session, "home_banner", True)

    with pytest.raises(ads.AdInputError, match="Disable"):
        await ads.remove_image(db_session, "home_banner")

    await ads.set_text(db_session, "home_banner", "Now with text")
    await ads.remove_image(db_session, "home_banner")
    ad = await ads.load_slot(db_session, "home_banner")
    assert (ad.image, ad.image_content_type, ad.image_hash, ad.enabled) == (None, None, None, True)


async def test_clear_removes_content_and_disables(db_session):
    await ads.set_text(db_session, "home_banner", "Ad")
    await ads.set_link(db_session, "home_banner", "https://example.com")
    await ads.set_image(db_session, "home_banner", PNG)
    await ads.set_enabled(db_session, "home_banner", True)

    await ads.clear_slot(db_session, "home_banner")

    assert await ads.load_enabled_ads(db_session) == {}
    ad = await ads.load_slot(db_session, "home_banner")
    assert ad is None or (ad.text, ad.link_url, ad.image, ad.enabled) == (None, None, None, False)


async def test_too_long_link_is_refused(db_session):
    link = "https://example.com/" + "a" * ads.MAX_LINK_LENGTH

    with pytest.raises(ads.AdInputError, match="longer than 500"):
        await ads.set_link(db_session, "home_banner", link)


async def test_off_actions_on_a_slot_with_no_row_insert_nothing(db_session):
    await ads.remove_image(db_session, "home_banner")
    await ads.set_enabled(db_session, "practice_banner", False)
    await ads.clear_slot(db_session, "exam_result")

    assert await db_session.scalar(select(func.count()).select_from(AdSlot)) == 0


async def test_first_write_racing_another_tap_does_not_fail(db_sessionmaker):
    """A double tap: another session inserts the same new slot first."""
    async with db_sessionmaker() as other_tap, db_sessionmaker() as session:
        await other_tap.execute(insert(AdSlot).values(slot="home_banner", text="Other tap"))
        write = asyncio.create_task(ads.set_text(session, "home_banner", "Mine"))
        await asyncio.sleep(0.2)  # the write now waits for the other tap's row
        await other_tap.commit()
        await write

    async with db_sessionmaker() as session:
        assert (await ads.load_slot(session, "home_banner")).text == "Mine"


async def test_enabled_ads_are_loaded_without_the_image_bytes(db_session, db_sessionmaker):
    await ads.set_image(db_session, "home_banner", PNG)
    await ads.set_enabled(db_session, "home_banner", True)

    async with db_sessionmaker() as session:
        ad = (await ads.load_enabled_ads(session))["home_banner"]

        assert "image" in inspect(ad).unloaded
        with pytest.raises(InvalidRequestError, match="raiseload"):
            ad.image
        assert ads.image_url(ad) == f"/api/ads/home_banner/image/{ad.image_hash}"
