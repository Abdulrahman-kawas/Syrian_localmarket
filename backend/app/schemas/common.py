"""Shapes used all over the API. Response fields have no defaults on purpose: a service
that forgets one fails its tests instead of sending an incomplete answer."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.text import has_long_number
from app.core.types import Money, Ts
from app.reference import Badge, ProviderKind

Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]
# PostgreSQL cannot store the character NUL, and nobody types it.
NO_NUL = r"^[^\x00]*$"


def text(minimum: int, maximum: int) -> StringConstraints:
    return StringConstraints(
        strip_whitespace=True, min_length=minimum, max_length=maximum, pattern=NO_NUL
    )


Name = Annotated[str, text(1, 50)]


class AddressIn(BaseModel):
    """Section 19.1. Empty parts are left out, and none may carry a phone number."""

    quarter: Annotated[str, text(0, 60)] | None = None
    street: Annotated[str, text(0, 80)] | None = None
    building: Annotated[str, text(0, 40)] | None = None
    floor: Annotated[str, text(0, 20)] | None = None
    landmark: Annotated[str, text(0, 120)] | None = None

    @field_validator("*")
    @classmethod
    def _an_address(cls, part: str | None) -> str | None:
        if part and has_long_number(part):
            raise ValueError("a number this long does not belong in an address")
        return part or None


class DeliveryOffer(BaseModel):
    """The giver also brings it. ``pickup`` false: only that."""

    pickup: bool = True
    fee: Decimal = Field(default=Decimal(0), ge=0, le=10_000_000, decimal_places=2)


class KeeperIn(BaseModel):
    """Whoever keeps it for the giver: a neighbour, a relative, another shop."""

    name: Annotated[str, text(2, 60)]
    phone: Annotated[str, text(1, 30)] | None = None


class DeliveryAddress(BaseModel):
    street: Annotated[str, text(0, 80)] | None = None
    building: Annotated[str, text(0, 80)] | None = None
    floor: Annotated[str, text(0, 80)] | None = None
    landmark: Annotated[str, text(0, 80)] | None = None


class DeliveryTo(BaseModel):
    address: DeliveryAddress
    phone: Annotated[str, text(1, 30)]


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Keeper(Out):
    name: str
    phone: str | None


class Image(Out):
    id: uuid.UUID
    w240: str
    w640: str
    w1280: str
    width: int
    height: int
    color: str


class Area(Out):
    name_ar: str
    name_en: str


class Address(Out):
    quarter: str | None
    street: str | None
    building: str | None
    floor: str | None
    landmark: str | None


class Point(Out):
    lat: float
    lng: float


class PublicPoint(Point):
    exact: bool


class ProviderRef(Out):
    id: uuid.UUID
    name: str | None
    kind: ProviderKind


class Trust(Out):
    """Section 14.1. Of a giver it says only what they gave."""

    verified: bool
    phone_confirmed: bool
    alias: bool
    deals: int
    people: int
    last_deal: Literal["week", "month", "older"] | None
    since: Ts
    badge: Badge


class Created(Out):
    id: uuid.UUID


class DeviceLocation(BaseModel):
    lat: Latitude
    lng: Longitude
    accuracy_m: float | None = None


__all__ = [
    "Address",
    "AddressIn",
    "Area",
    "Created",
    "DeviceLocation",
    "Image",
    "Latitude",
    "Longitude",
    "Name",
    "Out",
    "Point",
    "ProviderRef",
    "PublicPoint",
    "Trust",
    "Ts",
    "text",
]


class DeliveryOut(Out):
    pickup: bool
    fee: Money


class ClaimDeliveryOut(Out):
    address: DeliveryAddress
    phone: str | None
    fee: Money
