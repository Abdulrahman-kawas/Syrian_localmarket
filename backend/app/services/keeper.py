"""Somebody else keeps it for the giver and hands it over (docs/CONTRACT.md section 25).

They have no account. The giver sends them a link, and on that page they see who comes for
what, and type the number on that person's phone. The link opens one offer and nothing else,
and it is worth nothing once the giver names somebody else or takes the offer down.
"""

from __future__ import annotations

import secrets
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError
from app.models import Claim, Listing, User
from app.schemas.claims import HandoverEvent
from app.schemas.keeper import KeeperHandover
from app.services import handover, lifecycle, media
from app.services.claims import AFTERWARDS


def _opened(listing: Listing | None, code: str) -> Listing:
    kept = listing.keeper if listing else None
    if listing is None or not kept or not secrets.compare_digest(kept["code"] or "", code):
        raise AppError("NOT_FOUND")
    gone = listing.status == "withdrawn" or listing.pickup_end + AFTERWARDS <= clock.utcnow()
    if gone and not listing.qty_reserved:
        raise AppError("NOT_FOUND")
    return listing


def _split(link: str) -> tuple[uuid.UUID, str]:
    listing_id, _, code = link.partition(".")
    try:
        found = uuid.UUID(listing_id)
    except ValueError:
        raise AppError("NOT_FOUND") from None
    if not code.isascii():
        raise AppError("NOT_FOUND")
    return found, code


def page(db: Session, link: str) -> dict[str, Any]:
    listing_id, code = _split(link)
    listing = _opened(db.get(Listing, listing_id, populate_existing=True), code)
    now = clock.utcnow()
    people = db.execute(
        select(Claim, User)
        .join(User, User.id == Claim.claimant_id)
        .where(
            Claim.listing_id == listing.id, Claim.state == "reserved", Claim.hold_expires_at > now
        )
        .order_by(Claim.hold_expires_at, Claim.id)
    ).all()
    giver = db.get_one(User, listing.created_by)
    images = media.by_id(db, listing.media_ids[:1])
    assert listing.keeper
    return {
        "title": listing.title,
        "image": images.get(listing.media_ids[0]) if listing.media_ids else None,
        "giver_name": listing.provider_name or giver.shown_name,
        "keeper_name": listing.keeper["name"],
        "unit_label": listing.unit_label,
        "pickup_start": listing.pickup_start,
        "pickup_end": listing.pickup_end,
        "status": lifecycle.status_now(listing.status, listing.pickup_end, now),
        "handed": listing.qty_handed,
        "people": [
            {
                "claim_id": claim.id,
                "first_name": person.shown_name,
                "quantity": claim.quantity,
                "total_price": claim.total_price,
                "until": claim.hold_expires_at,
            }
            for claim, person in people
            if claim.delivery is None  # the giver brings these
        ],
    }


def hand_over(db: Session, link: str, data: KeeperHandover) -> dict[str, Any]:
    listing_id, code = _split(link)
    _opened(db.get(Listing, listing_id), code)
    listing, claim = lifecycle.locked_claim(db, data.claim_id)
    if listing.id != listing_id or claim.delivery is not None:
        raise AppError("NOT_FOUND")
    _opened(listing, code)
    live = len(data.number) == 4
    event = HandoverEvent(
        client_event_id=data.client_event_id,
        method="live_type" if live else "pickup_code",
        occurred_at=clock.utcnow(),
        number=data.number if live else None,
        code=None if live else data.number,
    )
    giver = db.get_one(User, listing.created_by)
    handover.settle(db, listing, claim, giver, "giver", event, keeper=True)
    return page(db, link)
