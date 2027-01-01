"""Section 31: shipping companies, and what goes with them."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, create_model

from app.core.types import Money, MoneyIn, Ts
from app.reference import GovernorateCode
from app.schemas.common import DeliveryAddress, Out, text

_Name = Annotated[str, text(2, 60)]
_Fee = Annotated[MoneyIn, Field(ge=0, le=10_000_000, decimal_places=2)]


class CarrierOut(Out):
    id: uuid.UUID
    name_ar: str
    name_en: str
    phone: str | None
    governorates: list[GovernorateCode]
    days: int
    to_door: bool
    collects: bool
    cold: bool
    fee_same: Money | None
    fee_other: Money | None


class Carriers(Out):
    items: list[CarrierOut]
    # What I chose for my newest offer that is shipped.
    mine: list[uuid.UUID]


class AdminCarrier(CarrierOut):
    is_on: bool
    offers: int
    on_the_way: int


class AdminCarriers(Out):
    # Whether people can choose them by now.
    open: bool
    items: list[AdminCarrier]


class CarrierIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name_ar: _Name
    name_en: _Name
    phone: Annotated[str, text(0, 30)] | None = None
    governorates: list[GovernorateCode] = Field(min_length=1, max_length=14)
    days: int = Field(ge=1, le=14)
    to_door: bool = True
    collects: bool = False
    cold: bool = False
    fee_same: _Fee | None = None
    fee_other: _Fee | None = None
    is_on: bool = True


# Any subset. The service merges it with what is stored and checks the result as a whole.
CarrierPatch: Any = create_model(
    "CarrierPatch",
    __config__=ConfigDict(extra="forbid"),
    **dict.fromkeys(CarrierIn.model_fields, (Any, None)),  # type: ignore[call-overload]
)


class ShippingTo(BaseModel):
    carrier_id: uuid.UUID
    governorate: GovernorateCode
    town: Annotated[str, text(2, 80)]
    # Fetched from the company's office there, not brought to the door.
    office: bool = False
    # Whom the company hands it to.
    name: _Name
    phone: Annotated[str, text(1, 30)]
    address: DeliveryAddress = Field(default_factory=DeliveryAddress)


class ShippingOut(Out):
    carrier: CarrierOut
    governorate: GovernorateCode | None
    town: str | None
    office: bool
    name: str | None
    fee_from: Money | None
    sent_at: Ts | None
    ref: str | None


class SentIn(BaseModel):
    ref: Annotated[str, text(0, 40)] | None = None
