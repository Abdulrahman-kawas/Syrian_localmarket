"""An offer on its way with a company (docs/CONTRACT.md section 31).

The customer picks the company when reserving and pays its fee at the door, by hand. Until
the company has the goods either side can step back. From then on only two things can
happen: the customer says that it arrived, or the giver says that it came back.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, invalid
from app.core.text import normalize_phone
from app.models import Carrier, Claim, Listing, User
from app.reference import LIVE_STATES
from app.schemas.shipping import ShippingTo
from app.services import carriers, claims, custody, lifecycle, providers
from app.services.notices import member_ids, notify


def order(db: Session, listing: Listing, data: ShippingTo) -> tuple[Carrier, dict[str, Any]]:
    """Which company, and what is kept on the claim: to whom and where to."""
    carriers.require_open()
    able = carriers.for_offers(db, [listing]).get(listing.id, [])
    carrier = next((one for one in able if one.id == data.carrier_id), None)
    if carrier is None:
        raise invalid("shipping.carrier_id", "this company does not take this offer")
    address = data.address
    if data.governorate not in carrier.governorates:
        raise invalid("shipping.governorate", "the company does not bring there")
    if not data.office:
        if not carrier.to_door:
            raise invalid("shipping.office", "the company only brings it to its office")
        if not (address.street or address.landmark):
            raise invalid("shipping.address", "a street or something near it")
    phone = normalize_phone(data.phone)
    if phone is None:
        raise invalid("shipping.phone", "not a phone number")
    return carrier, {
        "address": {name: value or None for name, value in address.model_dump().items()},
        "phone": phone,
        "fee": "0",
        "governorate": data.governorate,
        "town": data.town,
        "name": data.name,
        "office": data.office,
    }


def _shipped(db: Session, claim_id: uuid.UUID, user: User) -> tuple[Listing, Claim, Carrier]:
    """The claim, locked, if it goes with a company and is not over."""
    listing, claim, _ = claims.opened(db, claim_id, user)
    if claim.carrier_id is None:
        raise invalid("claim_id", "no company brings this one")
    return listing, claim, db.get_one(Carrier, claim.carrier_id)


def tell(
    db: Session, listing: Listing, claim: Claim, to: list[uuid.UUID], carrier: Carrier, state: str
) -> None:
    notify(
        db,
        to,
        "shipping",
        claim_id=claim.id,
        listing_id=listing.id,
        title=listing.title,
        state=state,
        company_ar=carrier.name_ar,
        company_en=carrier.name_en,
        ref=claim.sent_ref,
    )


def change(db: Session, claim_id: uuid.UUID, user: User, data: ShippingTo) -> dict[str, Any]:
    """Another company or another address, as long as nobody has carried it away."""
    listing, claim, _ = _shipped(db, claim_id, user)
    if claim.claimant_id != user.id:
        raise AppError("FORBIDDEN")
    if claim.state not in LIVE_STATES:
        raise AppError("INVALID_STATE", state=claim.state)
    if claim.sent_at:
        raise AppError("ALREADY_SENT")
    carrier, to = order(db, listing, data)
    if claim.carrier_id == carrier.id and claim.delivery == to:
        return claims.view(db, claim, user)
    claim.carrier_id, claim.delivery = carrier.id, to
    lifecycle.in_time(claim, carriers.last_day_out(listing, carrier))
    custody.record(
        db,
        listing,
        "shipping_changed",
        claim=claim,
        actor=user,
        giver=lifecycle.household_giver(db, listing),
        receiver=user,
        company=carrier.name_ar,
    )
    tell(db, listing, claim, member_ids(db, listing.provider_id), carrier, "changed")
    db.commit()
    return claims.view(db, claim, user)


def sent(db: Session, claim_id: uuid.UUID, user: User, ref: str | None) -> dict[str, Any]:
    """The company has it. From here on the goods have left the giver."""
    listing, claim, carrier = _shipped(db, claim_id, user)
    providers.require_member(db, claim.provider_id, user)
    if claim.sent_at:
        if claim.state not in LIVE_STATES:
            raise AppError("INVALID_STATE", state=claim.state)
        claim.sent_ref = ref or claim.sent_ref
        db.commit()
        return claims.view(db, claim, user)
    if claim.state == "awaiting_giver":
        raise AppError("AWAITING_GIVER")
    if claim.state == "expired" and claim.end_reason == "not_sent":
        _after_all(db, listing, claim)
    elif claim.state != "reserved":
        raise AppError("INVALID_STATE", state=claim.state)
    now = clock.utcnow()
    listing.qty_reserved -= claim.quantity
    listing.qty_handed += claim.quantity
    claim.sent_at, claim.sent_ref, claim.handed_by = now, ref or None, user.id
    claim.hold_expires_at = claim.due_at = now + lifecycle.ON_THE_WAY
    lifecycle.refresh_status(listing)
    receiver = lifecycle.receiver_of(db, claim)
    slip: dict[str, Any] = {"ref": ref} if ref else {}
    custody.record(
        db,
        listing,
        "shipped",
        claim=claim,
        actor=user,
        giver=lifecycle.household_giver(db, listing) or user,
        receiver=receiver,
        company=carrier.name_ar,
        **slip,
    )
    tell(db, listing, claim, [claim.claimant_id], carrier, "sent")
    db.commit()
    return claims.view(db, claim, user)


def _after_all(db: Session, listing: Listing, claim: Claim) -> None:
    """The company got it in time and the giver only says so now. It counts, as long as the
    units are still there and the customer's address is too."""
    assert claim.closed_at
    again = claim.is_free and db.scalar(
        select(Claim.id).where(
            Claim.listing_id == listing.id,
            Claim.claimant_id == claim.claimant_id,
            Claim.id != claim.id,
            Claim.state.in_((*LIVE_STATES, "completed")),
        )
    )
    late = claim.closed_at + claims.AFTERWARDS <= clock.utcnow()
    if late or again or claim.delivery is None or listing.available < claim.quantity:
        raise AppError("HOLD_EXPIRED")
    if claim.is_free:
        claim.unit_no = claims.free_unit(db, listing)
    claim.state, claim.end_reason, claim.closed_at = "reserved", None, None
    listing.qty_reserved += claim.quantity


def returned(db: Session, claim_id: uuid.UUID, user: User) -> dict[str, Any]:
    """Nobody took it at the other end, and the company brought it back."""
    listing, claim, carrier = _shipped(db, claim_id, user)
    providers.require_member(db, claim.provider_id, user)
    if claim.state not in LIVE_STATES or claim.sent_at is None:
        raise AppError("INVALID_STATE", state=claim.state)
    lifecycle.cancel(
        db, listing, claim, "returned", actor=user, event="returned", company=carrier.name_ar
    )
    tell(db, listing, claim, [claim.claimant_id], carrier, "returned")
    lifecycle.next_in_line(db, listing)
    db.commit()
    return claims.view(db, claim, user)
