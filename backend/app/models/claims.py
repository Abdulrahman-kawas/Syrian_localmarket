"""Claims, the proof that food changed hands, and the chain that records it."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import At, Base, CreatedAt, Id, one_of
from app.reference import ClaimState, EndReason, ProofMethod, ReportKind, ReportStatus

_LIVE = "state IN ('awaiting_giver', 'reserved')"
_COUNTED = "state IN ('awaiting_giver', 'reserved', 'completed')"


class Claim(Base):
    """One person's right to units of a listing, from the request to the handover."""

    __tablename__ = "claims"
    __table_args__ = (
        # One portion, one person: the database refuses what a bug might allow.
        Index(
            "uq_claims_unit",
            "listing_id",
            "unit_no",
            unique=True,
            postgresql_where=text(f"is_free AND {_COUNTED}"),
        ),
        Index(
            "uq_claims_person_listing",
            "claimant_id",
            "listing_id",
            unique=True,
            postgresql_where=text(f"is_free AND {_COUNTED}"),
        ),
        Index(
            "uq_claims_one_free",
            "claimant_id",
            unique=True,
            postgresql_where=text(f"is_free AND {_LIVE} AND sent_at IS NULL"),
        ),
        UniqueConstraint("claimant_id", "idempotency_key"),
        Index("ix_claims_listing", "listing_id", "id"),
        Index("ix_claims_claimant", "claimant_id", text("created_at DESC")),
        Index("ix_claims_provider", "provider_id", text("created_at DESC")),
        Index("ix_claims_live", "claimant_id", postgresql_where=text(_LIVE)),
        Index("ix_claims_provider_live", "provider_id", postgresql_where=text(_LIVE)),
        Index(
            "ix_claims_unanswered",
            "provider_id",
            postgresql_where=text("confirm_side IS NOT NULL"),
        ),
        Index("ix_claims_due", "due_at", postgresql_where=text(_LIVE)),
        Index("ix_claims_addresses", "closed_at", postgresql_where=text("delivery IS NOT NULL")),
        Index("ix_claims_carrier", "carrier_id", postgresql_where=text("carrier_id IS NOT NULL")),
        Index("ix_claims_completed", "completed_at", postgresql_where=text("state = 'completed'")),
        one_of("state", ClaimState),
        one_of("end_reason", EndReason),
        one_of("method", ProofMethod),
        CheckConstraint(
            f"NOT (is_free AND {_COUNTED}) OR (unit_no IS NOT NULL AND quantity = 1)", name="unit"
        ),
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("sent_at IS NULL OR carrier_id IS NOT NULL", name="sent"),
        CheckConstraint(
            "state <> 'completed' OR (completed_at IS NOT NULL AND method IS NOT NULL"
            " AND strength IS NOT NULL)",
            name="completed",
        ),
    )

    id: Mapped[Id]
    record_no: Mapped[str] = mapped_column(String(11), unique=True)
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id"))
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"))
    claimant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    idempotency_key: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    device_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    is_free: Mapped[bool]
    unit_no: Mapped[int | None] = mapped_column(SmallInteger)
    quantity: Mapped[int]
    total_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    # {address, phone, fee} when it is brought to the receiver, and {name, governorate, town,
    # office} with them when a company brings it; cleared soon after.
    delivery: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # The company, since when it has the goods, and the number on its slip (section 31). Once
    # it has them they count as handed, and ``due_at`` is when we stop waiting for a word.
    carrier_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("carriers.id"))
    sent_at: Mapped[At | None]
    sent_ref: Mapped[str | None] = mapped_column(String(40))
    state: Mapped[str] = mapped_column(String(14))
    end_reason: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[CreatedAt]
    accept_by: Mapped[At | None]
    accepted_at: Mapped[At | None]
    hold_expires_at: Mapped[At | None]
    # When the system must act if nobody does: accept_by, or the hold plus its grace.
    due_at: Mapped[At | None]
    closed_at: Mapped[At | None]
    # A late proof showed that the person had been there after all.
    no_show_excused: Mapped[bool] = mapped_column(default=False)
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    receiver_phone_shared: Mapped[bool] = mapped_column(default=False)
    # The member of the giving side who shared their own number.
    giver_phone_of: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    tap_used: Mapped[bool] = mapped_column(default=False)
    type_fails: Mapped[int] = mapped_column(SmallInteger, default=0)
    code_fails: Mapped[int] = mapped_column(SmallInteger, default=0)
    code_locked_until: Mapped[At | None]

    method: Mapped[str | None] = mapped_column(String(11))
    strength: Mapped[int | None] = mapped_column(SmallInteger)
    by_delegate: Mapped[bool | None]
    occurred_at: Mapped[At | None]
    completed_at: Mapped[At | None]
    handed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    distance_m: Mapped[int | None]
    # Attest: the side that still has to answer (null once it did) and until when.
    confirm_side: Mapped[str | None] = mapped_column(String(8))
    confirm_by: Mapped[At | None]
    confirmed_at: Mapped[At | None]
    disputed_at: Mapped[At | None]
    # Part of the giver's and the receiver's trust numbers (contract 14.1).
    counted: Mapped[bool] = mapped_column(default=False, server_default=text("false"))


class HandoverPresence(Base):
    """What the receiver's phone shows right now (section 8.3). Unlogged on purpose."""

    __tablename__ = "handover_presence"
    __table_args__ = {"prefixes": ["UNLOGGED"]}

    claim_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    last_seen: Mapped[At | None] = mapped_column(index=True)
    showing_step: Mapped[int | None]
    told_step: Mapped[int | None]
    pin_step: Mapped[int | None]
    pin_until: Mapped[At | None]
    pin_ready: Mapped[bool] = mapped_column(default=False)
    last_issued_step: Mapped[int] = mapped_column(default=0)


class HandoverEventRow(Base):
    """The answer given to each client event, so a repeated one gets the same answer."""

    __tablename__ = "handover_events"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    client_event_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    claim_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("claims.id"), index=True)
    result: Mapped[str] = mapped_column(String(20))
    code: Mapped[str | None] = mapped_column(String(30))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[CreatedAt]


class PartySnapshot(Base):
    """Who a person was at a moment. The chain holds ``id`` and ``digest``.

    ``digest`` is an HMAC keyed by this row's own ``salt``. Erasing phone, e-mail and salt
    later leaves the chain intact and the digest useless for guessing.
    """

    __tablename__ = "party_snapshots"
    __table_args__ = (Index("ix_party_snapshots_user", "user_id", text("id DESC")),)

    id: Mapped[Id]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    alias: Mapped[str | None] = mapped_column(String(30))
    phone: Mapped[str | None] = mapped_column(String(16))
    email: Mapped[str | None] = mapped_column(String(254))
    salt: Mapped[bytes | None] = mapped_column(LargeBinary)
    digest: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[CreatedAt]


class CustodyEvent(Base):
    """One link. ``body`` is what is hashed; the other columns only help to find it."""

    __tablename__ = "custody_events"
    __table_args__ = (
        UniqueConstraint("listing_id", "seq"),
        Index("ix_custody_events_claim", "claim_id", "id"),
        Index("ix_custody_events_provider", "provider_id", text("id DESC")),
        Index("ix_custody_events_actor", "actor_id", text("id DESC")),
        Index("ix_custody_events_giver", "giver_id", text("id DESC")),
        Index("ix_custody_events_receiver", "receiver_id", text("id DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id"))
    seq: Mapped[int]
    event: Mapped[str] = mapped_column(String(20))
    claim_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("claims.id"))
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    giver_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    receiver_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    occurred_at: Mapped[At]
    recorded_at: Mapped[At]
    body: Mapped[str] = mapped_column(Text)
    hash: Mapped[bytes] = mapped_column(LargeBinary)


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        Index("ix_reports_status", "status", text("id DESC")),
        one_of("kind", ReportKind),
        one_of("status", ReportStatus),
    )

    id: Mapped[Id]
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), default="open")
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    claim_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("claims.id"), index=True)
    listing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("listings.id"), index=True)
    against_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    note: Mapped[str | None] = mapped_column(Text)
    # How to answer somebody without an account who wrote to us (contract, section 21).
    contact: Mapped[str | None] = mapped_column(String(120))
    media_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    admin_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[CreatedAt]


__all__ = [
    "Claim",
    "CustodyEvent",
    "HandoverEventRow",
    "HandoverPresence",
    "PartySnapshot",
    "Report",
]
