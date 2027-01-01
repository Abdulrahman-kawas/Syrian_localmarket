"""Section 19: the map, street by street."""

from __future__ import annotations

import uuid
from typing import Literal

from app.reference import ProviderKind
from app.schemas.common import Address, Area, Out


class ShopPin(Out):
    id: uuid.UUID
    name: str
    kind: ProviderKind
    lat: float
    lng: float
    verified: bool
    address: Address | None
    # Null for whoever has not signed in.
    live_offers: int | None


class ShopPins(Out):
    items: list[ShopPin]
    capped: bool


class StreetShops(Out):
    items: list[ShopPin]


class StreetNear(Out):
    name_ar: str
    name_en: str | None
    distance_m: int


class ShopNear(Out):
    id: uuid.UUID
    name: str
    kind: ProviderKind
    distance_m: int


class GeoAddress(Out):
    supported: bool
    governorate: str | None
    place: Area | None
    quarter: str | None
    streets: list[StreetNear]
    near: list[ShopNear]


class GeoHit(Out):
    type: Literal["place", "street", "shop"]
    id: uuid.UUID
    name_ar: str
    name_en: str | None
    area: Area
    governorate: str
    lat: float
    lng: float
