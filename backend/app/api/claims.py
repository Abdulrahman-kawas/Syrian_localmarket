"""Sections 7 and 8: claims and handover."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, status

from app.api.deps import Caller, Db, DeviceId, IdempotencyKey
from app.core.pages import Cursor, Limit, Page
from app.core.rate_limit import spend
from app.schemas.claims import (
    CancelIn,
    ClaimIn,
    ClaimOut,
    ConfirmIn,
    GiverAbsentIn,
    HandoverEvent,
    PresenceIn,
    PresenceOut,
    ReportIn,
    SharePhoneIn,
    SyncAnswer,
    SyncIn,
    TilesOut,
)
from app.schemas.common import Created
from app.schemas.shipping import SentIn, ShippingTo
from app.services import claims, handover, shipping

router = APIRouter(tags=["claims"])


@router.post("/claims", status_code=status.HTTP_201_CREATED, response_model=ClaimOut)
def post_claim(data: ClaimIn, user: Caller, key: IdempotencyKey, device: DeviceId, db: Db) -> Any:
    spend("claim", user.id)
    return claims.create(db, user, data, key, device)


@router.get("/claims", response_model=Page[ClaimOut])
def get_claims(
    user: Caller,
    db: Db,
    role: Literal["receiver", "giver"] = "receiver",
    state: Literal["open", "closed"] = "open",
    provider_id: uuid.UUID | None = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return claims.search(db, user, role, state, provider_id, limit, cursor)


@router.get("/claims/{claim_id}", response_model=ClaimOut)
def get_claim(claim_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return claims.get(db, claim_id, user)


@router.post("/claims/{claim_id}/accept", response_model=ClaimOut)
def accept(claim_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return claims.accept(db, claim_id, user)


@router.post("/claims/{claim_id}/decline", response_model=ClaimOut)
def decline(claim_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return claims.decline(db, claim_id, user)


@router.post("/claims/{claim_id}/cancel", response_model=ClaimOut)
def cancel(claim_id: uuid.UUID, user: Caller, db: Db, data: CancelIn | None = None) -> Any:
    return claims.cancel(db, claim_id, user, data.reason if data else None)


# --- With a shipping company (section 31) ---------------------------------------
@router.put("/claims/{claim_id}/shipping", response_model=ClaimOut)
def put_shipping(claim_id: uuid.UUID, data: ShippingTo, user: Caller, db: Db) -> Any:
    return shipping.change(db, claim_id, user, data)


@router.post("/claims/{claim_id}/sent", response_model=ClaimOut)
def post_sent(claim_id: uuid.UUID, user: Caller, db: Db, data: SentIn | None = None) -> Any:
    return shipping.sent(db, claim_id, user, data.ref if data else None)


@router.post("/claims/{claim_id}/returned", response_model=ClaimOut)
def post_returned(claim_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return shipping.returned(db, claim_id, user)


@router.post("/claims/{claim_id}/share-phone", response_model=ClaimOut)
def share_phone(claim_id: uuid.UUID, data: SharePhoneIn, user: Caller, db: Db) -> Any:
    return claims.share_phone(db, claim_id, user, data.on)


@router.post("/claims/{claim_id}/giver-absent", response_model=ClaimOut)
def giver_absent(
    claim_id: uuid.UUID, user: Caller, db: Db, data: GiverAbsentIn | None = None
) -> Any:
    return claims.giver_absent(db, claim_id, user, data.device_location if data else None)


@router.post("/claims/{claim_id}/presence", response_model=PresenceOut)
def presence(claim_id: uuid.UUID, data: PresenceIn, user: Caller, db: Db) -> Any:
    spend("presence", claim_id)
    return handover.presence(db, claim_id, user, data.showing_step)


@router.post("/claims/{claim_id}/tiles", response_model=TilesOut)
def tiles(claim_id: uuid.UUID, user: Caller, db: Db) -> Any:
    spend("presence", f"{claim_id}/tiles")
    return handover.tiles(db, claim_id, user)


@router.post("/claims/{claim_id}/handover", response_model=ClaimOut)
def finish(claim_id: uuid.UUID, event: HandoverEvent, user: Caller, db: Db) -> Any:
    spend("handover", claim_id)
    return handover.finish(db, claim_id, user, event)


@router.post("/claims/{claim_id}/confirm", response_model=ClaimOut)
def confirm(claim_id: uuid.UUID, data: ConfirmIn, user: Caller, db: Db) -> Any:
    spend("handover", claim_id)
    return handover.confirm(db, claim_id, user, data.agree, data.note)


@router.post(
    "/claims/{claim_id}/report", status_code=status.HTTP_201_CREATED, response_model=Created
)
def report(claim_id: uuid.UUID, data: ReportIn, user: Caller, db: Db) -> Any:
    return claims.report(db, claim_id, user, data)


@router.post("/handovers/sync", response_model=list[SyncAnswer])
def sync(data: SyncIn, user: Caller, db: Db) -> Any:
    return handover.sync(db, user, data.events)
