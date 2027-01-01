"""Section 22: the words of an offer, read from its picture."""

from __future__ import annotations

from typing import Annotated, Any

import anyio
from fastapi import APIRouter, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.api.deps import Caller, Db
from app.api.media import image_slots
from app.core.errors import AppError
from app.core.rate_limit import spend
from app.db.session import leave
from app.media.upload import small_copy
from app.providers.ai import ai
from app.reference import Locale
from app.schemas.catalog import DraftOut
from app.services import drafts

router = APIRouter(prefix="/listings", tags=["listings"])

# Waiting for an answer takes seconds, so these wait apart from everything else.
_slots = anyio.CapacityLimiter(8)


@router.post("/draft", response_model=DraftOut)
async def post_draft(
    file: UploadFile, user: Caller, db: Db, lang: Annotated[Locale, Form()] = "ar"
) -> Any:
    model = ai()
    if model is None:
        raise AppError("FEATURE_OFF", "Drafts from a picture are not switched on")
    user_id = user.id
    # The connection goes back to the pool while others work.
    await run_in_threadpool(db.commit)
    leave(db)
    raw = await file.read()
    picture = await anyio.to_thread.run_sync(
        small_copy, raw, file.content_type or "", limiter=image_slots
    )
    # Counted only now: a file that is no picture costs nothing.
    await run_in_threadpool(spend, "draft", user_id)
    await run_in_threadpool(spend, "draft_total", "everybody")
    return await anyio.to_thread.run_sync(drafts.write, model, picture, lang, limiter=_slots)
