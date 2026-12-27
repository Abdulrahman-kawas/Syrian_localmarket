"""Section 11: administration."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Query

from app.api.deps import Admin, Db
from app.core.errors import AppError
from app.core.pages import Cursor, Limit, Page
from app.core.types import TsIn
from app.schemas.admin import CustodyEventOut, Trace
from app.services import admin, trace

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/trace", response_model=Trace | Page[CustodyEventOut])
def get_trace(
    who: Admin,
    db: Db,
    claim_id: uuid.UUID | None = None,
    listing_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    since: Annotated[TsIn | None, Query(alias="from")] = None,
    before: Annotated[TsIn | None, Query(alias="to")] = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    targets = {
        "claim": claim_id,
        "listing": listing_id,
        "user": user_id,
        "provider": provider_id,
    }
    chosen = [(kind, target) for kind, target in targets.items() if target]
    if len(chosen) != 1:
        raise AppError("BAD_REQUEST", "Give one of claim_id, listing_id, user_id, provider_id")
    kind, target = chosen[0]
    result: dict[str, Any]
    if claim_id:
        result = trace.of_claim(db, claim_id)
    elif listing_id:
        result = trace.of_listing(db, listing_id)
    else:
        result = trace.of_party(
            db,
            user_id=user_id,
            provider_id=provider_id,
            since=since,
            before=before,
            limit=limit,
            cursor=cursor,
        )
    admin.audit(db, who, "trace_read", kind, target)
    db.commit()
    return result
