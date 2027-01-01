"""Section 6: uploading a picture."""

from __future__ import annotations

from typing import Any

import anyio
from fastapi import APIRouter, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.deps import Caller, Db
from app.core.config import settings
from app.core.ids import uuid7
from app.core.rate_limit import spend
from app.db.session import outside
from app.media.upload import process_upload
from app.schemas.common import Image
from app.services import media

router = APIRouter(prefix="/media", tags=["media"])

# Shrinking a photo keeps a CPU busy for a while; a few at a time leave the rest of the
# server responsive, and the others wait their turn.
image_slots = anyio.CapacityLimiter(settings.image_workers)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=Image)
async def post_media(file: UploadFile, user: Caller, db: Db) -> Any:
    await run_in_threadpool(spend, "media", user.id)
    raw = await file.read()
    # The connection goes back to the pool while the CPU works.
    await run_in_threadpool(db.commit)
    media_id = uuid7()
    async with outside(db):
        stored = await anyio.to_thread.run_sync(
            process_upload, raw, file.content_type or "", media_id, limiter=image_slots
        )
    return await run_in_threadpool(media.add, db, user, media_id, stored)
