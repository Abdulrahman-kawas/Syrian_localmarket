"""Sections 3, 7 and 8: claims and handover."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.types import Digits, Money, Ts, TsIn
from app.reference import (
    ClaimState,
    EndReason,
    PickupPlace,
    ProofMethod,
    SyncResult,
    TilesState,
)
from app.schemas.catalog import Card
from app.schemas.common import (
    Address,
    ClaimDeliveryOut,
    DeliveryTo,
    DeviceLocation,
    Keeper,
    Out,
    ProviderRef,
    Trust,
    text,
)
from app.schemas.invoices import InvoiceRef
from app.schemas.shipping import ShippingOut, ShippingTo


class Counterparty(Out):
    first_name: str | None
    completed_count: int
    phone: str | None
    trust: Trust
    # For the giver, while they decide.
    no_shows_90d: int | None


class Pickup(Out):
    place: PickupPlace
    lat: float
    lng: float
    address: Address | None
    address_note: str | None
    # The number the giver left for whoever comes.
    phone: str | None
    # Somebody else hands it over.
    keeper: Keeper | None


class ProofKit(Out):
    live_key: str
    qr_token: str
    pickup_code: str


class ProofState(Out):
    tap_allowed: bool
    type_attempts_left: int
    code_attempts_left: int
    code_locked_until: Ts | None


class Handover(Out):
    method: ProofMethod
    strength: int
    by_delegate: bool
    occurred_at: Ts
    completed_at: Ts
    handed_by_name: str | None
    needs_my_confirmation: bool
    confirm_by: Ts | None
    confirmed_at: Ts | None
    disputed_at: Ts | None


class ClaimOut(Out):
    id: uuid.UUID
    record_no: str
    role: Literal["receiver", "giver"]
    state: ClaimState
    end_reason: EndReason | None
    quantity: int
    is_free: bool
    total_price: Money | None
    created_at: Ts
    accept_by: Ts | None
    accepted_at: Ts | None
    hold_expires_at: Ts | None
    server_time: Ts
    listing: Card
    provider: ProviderRef
    counterparty: Counterparty
    my_phone_shared: bool
    pickup: Pickup | None
    delivery: ClaimDeliveryOut | None
    # When a company brings it.
    shipping: ShippingOut | None
    proof_kit: ProofKit | None
    proof: ProofState
    handover: Handover | None
    # When something was paid for it.
    invoice: InvoiceRef | None
    conversation_id: uuid.UUID | None
    can_report_until: Ts | None


class ClaimIn(BaseModel):
    listing_id: uuid.UUID
    quantity: int = Field(default=1, ge=1, le=60_000)
    delivery: DeliveryTo | None = None
    shipping: ShippingTo | None = None


class CancelIn(BaseModel):
    reason: Annotated[str, text(0, 200)] | None = None


class SharePhoneIn(BaseModel):
    on: bool


class GiverAbsentIn(BaseModel):
    device_location: DeviceLocation | None = None


class PresenceIn(BaseModel):
    showing_step: int | None = Field(default=None, ge=0, le=2**31 - 1)


class PresenceOut(Out):
    server_time: Ts
    show_step: int
    changes_at: Ts
    tap_allowed: bool
    claim_state: ClaimState
    poll_after_s: int


class TilesOut(Out):
    state: TilesState
    tiles: list[str] | None
    expires_at: Ts | None
    poll_after_s: int


class HandoverEvent(BaseModel):
    client_event_id: uuid.UUID
    method: Literal["qr", "live_tap", "live_type", "pickup_code", "attest"]
    occurred_at: TsIn
    qr: Annotated[str, Field(max_length=300)] | None = None
    number: Digits | None = Field(default=None, max_length=10)
    code: Digits | None = Field(default=None, max_length=10)
    device_location: DeviceLocation | None = None

    @model_validator(mode="after")
    def _has_its_proof(self) -> HandoverEvent:
        needed = {"qr": "qr", "live_tap": "number", "live_type": "number", "pickup_code": "code"}
        field = needed.get(self.method)
        if field and not getattr(self, field):
            raise ValueError(f"{self.method} needs {field}")
        return self


class SyncEvent(HandoverEvent):
    claim_id: uuid.UUID


class SyncIn(BaseModel):
    events: list[SyncEvent] = Field(max_length=50)


class SyncAnswer(Out):
    client_event_id: uuid.UUID
    claim_id: uuid.UUID
    result: SyncResult
    code: str | None
    claim: ClaimOut | None


class ConfirmIn(BaseModel):
    agree: bool
    note: Annotated[str, text(0, 1000)] | None = None


class ReportIn(BaseModel):
    kind: Literal["ill", "smell", "mould", "not_as_described", "wrong_person", "behaviour", "other"]
    note: Annotated[str, text(0, 1000)] | None = None
    media_ids: list[uuid.UUID] = Field(default_factory=list, max_length=5)
