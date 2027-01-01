"""Shipping companies: which there are, and which can take an offer (contract, section 31)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.errors import AppError, invalid
from app.core.ids import uuid7
from app.core.text import normalize_landline, normalize_phone
from app.models import Carrier, Claim, Listing, User
from app.reference import LIVE_STATES
from app.schemas.shipping import CarrierIn
from app.services.audit import audit

NEEDS_COLD = ("meat", "fish", "dairy_eggs", "frozen")
_FIELDS = (
    "id",
    "name_ar",
    "name_en",
    "phone",
    "governorates",
    "days",
    "to_door",
    "collects",
    "cold",
    "fee_same",
    "fee_other",
)


def require_open() -> None:
    if not settings.shipping:
        raise AppError("FEATURE_OFF", feature="shipping")


def view(carrier: Carrier) -> dict[str, Any]:
    return {name: getattr(carrier, name) for name in _FIELDS}


# --- Who can take it? ---------------------------------------------------------
def last_day_out(offer: Any, carrier: Carrier) -> datetime | None:
    """Until when the company must have it to arrive in time. None without an expiry date."""
    if offer.expiry_date is None:
        return None
    return clock.end_of_day(offer.expiry_date - timedelta(days=carrier.days))


def why_not(offer: Any, carrier: Carrier) -> str | None:
    """``offer`` is a listing, or a row with the columns of a card."""
    if offer.category == "cooked" or offer.cooked_at is not None:
        return "cooked food is not shipped"
    if offer.paid_forward:
        return "somebody paid for these portions"
    if offer.governorate not in carrier.governorates:
        return "the company does not collect there"
    if offer.price is not None and not carrier.collects:
        return "the company does not take the price for the seller"
    if offer.category in NEEDS_COLD and not carrier.cold:
        return "the company does not keep it cold"
    if offer.expiry_date and (offer.expiry_date - clock.today()).days <= carrier.days:
        return "it would arrive too late"
    return None


def for_offers(db: Session, rows: Sequence[Any]) -> dict[uuid.UUID, list[Carrier]]:
    """Of each offer, the companies that can take it today. Costs nothing while locked."""
    if not settings.shipping:
        return {}
    wanted = {carrier_id for row in rows for carrier_id in row.carriers}
    if not wanted:
        return {}
    known = _open(db, wanted)
    return {
        row.id: [known[i] for i in row.carriers if i in known and why_not(row, known[i]) is None]
        for row in rows
    }


def _open(db: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, Carrier]:
    rows = db.scalars(select(Carrier).where(Carrier.id.in_(ids), Carrier.is_on))
    return {row.id: row for row in rows}


def check_choice(db: Session, listing: Listing, before: Sequence[uuid.UUID] = ()) -> None:
    """What the seller picked just now must be able to take it. ``before`` they had already."""
    new = set(listing.carriers) - set(before)
    if not new:
        return
    require_open()
    known = _open(db, new)
    for carrier_id in new:
        issue = why_not(listing, known[carrier_id]) if carrier_id in known else "unknown"
        if issue:
            raise invalid("carriers", issue)


def choices(db: Session, user: User) -> dict[str, Any]:
    require_open()
    newest = db.scalar(
        select(Listing.carriers)
        .where(Listing.created_by == user.id, func.cardinality(Listing.carriers) > 0)
        .order_by(Listing.id.desc())
        .limit(1)
    )
    rows = db.scalars(select(Carrier).where(Carrier.is_on).order_by(Carrier.id)).all()
    there = {row.id for row in rows}
    return {
        "items": [view(row) for row in rows],
        "mine": [carrier_id for carrier_id in newest or () if carrier_id in there],
    }


def fee_from(carrier: Carrier, here: str, there: str | None) -> Decimal | None:
    """What the company charges from, as far as we know."""
    if there is None:
        return None
    return carrier.fee_same if here == there else carrier.fee_other


# --- Kept by an administrator -------------------------------------------------
def everything(db: Session) -> dict[str, Any]:
    rows = db.scalars(select(Carrier).order_by(Carrier.is_on.desc(), Carrier.id)).all()
    return {"open": settings.shipping, "items": [_counted(db, row) for row in rows]}


def _counted(db: Session, carrier: Carrier) -> dict[str, Any]:
    offers = select(func.count()).where(
        Listing.carriers.contains([carrier.id]),
        Listing.status.in_(("active", "reserved")),
        Listing.pickup_end > clock.utcnow(),
    )
    away = select(func.count()).where(
        Claim.carrier_id == carrier.id,
        Claim.sent_at.is_not(None),
        Claim.state.in_(LIVE_STATES),
    )
    return {
        **view(carrier),
        "is_on": carrier.is_on,
        "offers": db.scalar(offers) or 0,
        "on_the_way": db.scalar(away) or 0,
    }


def _write(carrier: Carrier, data: CarrierIn) -> None:
    for name, value in data.model_dump().items():
        setattr(carrier, name, value)
    carrier.governorates = list(dict.fromkeys(data.governorates))
    carrier.phone = None
    if data.phone:
        carrier.phone = normalize_phone(data.phone) or normalize_landline(data.phone)
        if carrier.phone is None:
            raise invalid("phone", "not a phone number")


def add(db: Session, admin: User, data: CarrierIn) -> dict[str, Any]:
    carrier = Carrier(id=uuid7(), created_at=clock.utcnow())
    _write(carrier, data)
    db.add(carrier)
    audit(db, admin, "carrier_add", "carrier", carrier.id)
    db.commit()
    return _counted(db, carrier)


def edit(db: Session, admin: User, carrier_id: uuid.UUID, patch: Any) -> dict[str, Any]:
    carrier = db.get(Carrier, carrier_id, with_for_update=True)
    if carrier is None:
        raise AppError("NOT_FOUND")
    given = {name: getattr(patch, name) for name in patch.model_fields_set}
    before = {name: getattr(carrier, name) for name in CarrierIn.model_fields}
    try:
        data = CarrierIn.model_validate({**before, **given})
    except ValidationError as exc:
        first = exc.errors()[0]
        raise invalid(".".join(str(part) for part in first["loc"]), first["msg"]) from None
    _write(carrier, data)
    audit(db, admin, "carrier_edit", "carrier", carrier.id)
    db.commit()
    return _counted(db, carrier)
