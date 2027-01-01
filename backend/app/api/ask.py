"""Section 30: a sentence in somebody's own words."""

from __future__ import annotations

from typing import Any

import anyio
from fastapi import APIRouter
from starlette.concurrency import run_in_threadpool

from app.api.deps import Caller, Db
from app.core.errors import AppError
from app.core.rate_limit import spend
from app.db.session import leave
from app.providers.ai import ai
from app.schemas.ask import AskIn, AskOut
from app.services import asks

router = APIRouter(tags=["ask"])

# Waiting for an answer takes seconds, so these wait apart from everything else.
_slots = anyio.CapacityLimiter(16)


@router.post("/ask", response_model=AskOut)
async def post_ask(data: AskIn, user: Caller, db: Db) -> Any:
    model = ai()
    if model is None:
        raise AppError("FEATURE_OFF", "Questions in your own words are not switched on")
    user_id = user.id
    # The connection goes back to the pool while others work.
    await run_in_threadpool(db.commit)
    leave(db)
    await run_in_threadpool(spend, "ask", user_id)
    await run_in_threadpool(spend, "ask_total", "everybody")
    return await anyio.to_thread.run_sync(asks.sort_out, model, data.text, limiter=_slots)
