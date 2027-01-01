"""Section 23: paid for somebody else."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, status

from app.api.deps import Caller, Db, IdempotencyKey
from app.core.pages import Cursor, Limit, Page
from app.core.rate_limit import spend
from app.schemas.paid import GiftIn, PaidIn, PaidOut, PriceIn, SentIn
from app.services import paid

router = APIRouter(prefix="/paid", tags=["paid"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=PaidOut)
def ask(data: PaidIn, user: Caller, key: IdempotencyKey, db: Db) -> Any:
    spend("paid", user.id)
    return paid.ask(db, user, data, key)


@router.get("", response_model=Page[PaidOut])
def get_all(
    user: Caller,
    db: Db,
    side: Literal["payer", "shop"] = "payer",
    provider_id: uuid.UUID | None = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return paid.search(db, user, side, provider_id, limit, cursor)


@router.get("/{paid_id}", response_model=PaidOut)
def get_one(paid_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return paid.view(db, paid_id, user)


@router.post("/{paid_id}/price", response_model=PaidOut)
def say_price(paid_id: uuid.UUID, data: PriceIn, user: Caller, db: Db) -> Any:
    return paid.price(db, paid_id, user, data.amount)


@router.post("/{paid_id}/sent", response_model=PaidOut)
def say_sent(paid_id: uuid.UUID, data: SentIn, user: Caller, db: Db) -> Any:
    return paid.sent(db, paid_id, user, data)


@router.post("/{paid_id}/missing", response_model=PaidOut)
def say_missing(paid_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return paid.missing(db, paid_id, user)


@router.post("/{paid_id}/received", response_model=PaidOut)
def say_received(paid_id: uuid.UUID, data: GiftIn, user: Caller, db: Db) -> Any:
    return paid.received(db, paid_id, user, data)


@router.post("/{paid_id}/again", response_model=PaidOut)
def put_up_again(paid_id: uuid.UUID, data: GiftIn, user: Caller, db: Db) -> Any:
    return paid.again(db, paid_id, user, data)


@router.post("/{paid_id}/close", response_model=PaidOut)
def close(paid_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return paid.close(db, paid_id, user)
