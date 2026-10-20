"""GET /api/ads/{slot}/image/{image_hash}: the public image of an ad slot.

No auth: an <img> tag cannot send the Mini App's initData header, and the
image is shown to every user anyway. The hash in the URL is the image's
sha256 (backend.core.ads.image_url), so a new image gets a new URL and the
response may be cached forever. Missing slot, no image, a disabled slot or
an old hash: 404.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.ads import MINIAPP_SLOTS, load_slot
from backend.core.db import get_session

router = APIRouter(prefix="/api")

IMMUTABLE_CACHE = "public, max-age=31536000, immutable"


@router.get("/ads/{slot}/image/{image_hash}")
async def get_ad_image(
    slot: str, image_hash: str, session: AsyncSession = Depends(get_session)
) -> Response:
    """Serve the slot's image when the slot is enabled and the hash is current."""
    ad = await load_slot(session, slot) if slot in MINIAPP_SLOTS else None
    if ad is None or not ad.enabled or ad.image is None or ad.image_hash != image_hash:
        raise HTTPException(status_code=404)
    return Response(
        content=ad.image,
        media_type=ad.image_content_type,
        headers={"Cache-Control": IMMUTABLE_CACHE},
    )
