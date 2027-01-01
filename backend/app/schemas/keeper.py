"""Section 25: the page of whoever keeps it for the giver."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field

from app.core.types import Digits, Money, Ts
from app.reference import ListingStatus
from app.schemas.common import Image, Out


class Coming(Out):
    """Somebody who comes to fetch it."""

    claim_id: uuid.UUID
    first_name: str
    quantity: int
    total_price: Money | None
    until: Ts


class KeeperPage(Out):
    title: str
    image: Image | None
    giver_name: str
    keeper_name: str
    unit_label: str | None
    pickup_start: Ts
    pickup_end: Ts
    status: ListingStatus
    handed: int
    people: list[Coming]


class KeeperHandover(BaseModel):
    """The number on the phone of whoever came: four digits that change, or the six of the code."""

    client_event_id: uuid.UUID
    claim_id: uuid.UUID
    number: Digits = Field(min_length=4, max_length=6)


__all__ = ["KeeperHandover", "KeeperPage"]
