"""Section 11: administration."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from pydantic import BaseModel

from app.core.types import Ts
from app.reference import (
    ClaimState,
    CustodyEventName,
    ListingStatus,
    ProofMethod,
    ReportKind,
    ReportStatus,
    UserRole,
)
from app.schemas.catalog import Card, ProviderOut
from app.schemas.common import Image, Out, ProviderRef, text

Reason = Annotated[str, text(2, 500)]


class ByMethod(Out):
    qr: int
    live_tap: int
    live_type: int
    pickup_code: int
    attest: int


class GovernorateCount(Out):
    code: str
    active: int
    completed_7d: int


class Overview(Out):
    listings_active: int
    claims_open: int
    awaiting_now: int
    completed_today: int
    completed_7d: int
    by_method: ByMethod
    attest_unconfirmed: int
    disputes_open: int
    reports_open: int
    listings_frozen: int
    verifications_pending: int
    jobs_dead: int
    worker_last_seen: Ts | None
    by_governorate: list[GovernorateCount]


class Hit(Out):
    type: Literal["claim", "listing", "user", "provider"]
    id: uuid.UUID
    title: str
    subtitle: str


class Hits(Out):
    hits: list[Hit]


class AdminUser(Out):
    id: uuid.UUID
    first_name: str
    last_name: str
    alias: str | None
    verified: bool
    phone: str | None
    phone_verified: bool
    email: str | None
    governorate: str | None
    role: UserRole
    suspended: bool
    created_at: Ts


class AdminProviderRef(Out):
    id: uuid.UUID
    name: str | None
    kind: str
    role: str


class AdminUserDetail(AdminUser):
    providers: list[AdminProviderRef]
    no_shows_30d: int
    completed_pickups: int
    completed_handovers: int
    reports_against: int
    reports_by: int


class AdminProvider(ProviderOut):
    status: Literal["active", "suspended"]
    owner_id: uuid.UUID


class AdminReport(Out):
    id: uuid.UUID
    kind: ReportKind
    status: ReportStatus
    note: str | None
    contact: str | None
    images: list[Image]
    reporter: AdminUser | None
    claim_id: uuid.UUID | None
    record_no: str | None
    listing_id: uuid.UUID | None
    listing_title: str | None
    admin_note: str | None
    created_at: Ts
    updated_at: Ts


class ReportPatch(BaseModel):
    status: ReportStatus
    admin_note: Annotated[str, text(0, 2000)] | None = None


class ReasonIn(BaseModel):
    reason: Reason


class SuspendIn(BaseModel):
    on: bool
    reason: Reason


class NotifyTakersIn(BaseModel):
    kind: Literal["food_warning", "food_clear"]
    note_ar: Annotated[str, text(0, 300)] | None = None
    note_en: Annotated[str, text(0, 300)] | None = None


class Notified(Out):
    notified: int


class Person(Out):
    user_id: uuid.UUID | None
    name: str
    alias: str | None
    phone: str | None


class CustodyEventOut(Out):
    id: int
    seq: int
    event: CustodyEventName
    listing_id: uuid.UUID
    claim_id: uuid.UUID | None
    record_no: str | None
    actor: Person | None
    giver: Person | None
    provider: ProviderRef
    receiver: Person | None
    quantity: int | None
    method: ProofMethod | None
    strength: int | None
    by_delegate: bool | None
    distance_m: int | None
    detail: dict[str, Any]
    occurred_at: Ts
    recorded_at: Ts


class TracePickup(Out):
    lat: float
    lng: float
    address_note: str | None


class Taker(Out):
    claim_id: uuid.UUID
    record_no: str
    person: Person
    quantity: int
    state: ClaimState
    completed_at: Ts | None
    method: ProofMethod | None
    strength: int | None


class Trace(Out):
    listing: Card
    status: ListingStatus
    pickup: TracePickup
    chain_valid: bool
    events: list[CustodyEventOut]
    takers: list[Taker]
    reports: list[AdminReport]


class JobOut(Out):
    id: int
    kind: str
    run_at: Ts
    attempts: int
    last_error: str | None


class AuditOut(Out):
    id: uuid.UUID
    admin_name: str
    action: str
    target_type: str
    target_id: uuid.UUID | None
    note: str | None
    created_at: Ts
