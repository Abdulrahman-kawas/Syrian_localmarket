"""Reading the custody record: who gave what to whom, for administrators."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.pages import decode_cursor, encode_cursor, page
from app.models import Claim, CustodyEvent, Listing, PartySnapshot, Report, User
from app.services import cards, custody, reports


def of_listing(db: Session, listing_id: uuid.UUID) -> dict[str, Any]:
    """Everything about one batch: its chain, everybody who took from it, its reports."""
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise AppError("NOT_FOUND")
    rows = db.scalars(
        select(CustodyEvent).where(CustodyEvent.listing_id == listing.id).order_by(CustodyEvent.seq)
    ).all()
    claims = db.execute(
        select(Claim, User)
        .join(User, User.id == Claim.claimant_id)
        .where(Claim.listing_id == listing.id)
        .order_by(Claim.id)
    ).all()
    events = describe(db, rows)
    # The name a person had when they asked, even if the account is gone by now.
    then = {event["claim_id"]: event["receiver"] for event in events if event["receiver"]}
    about = select(Report).where(Report.listing_id == listing.id).order_by(Report.id.desc())
    return {
        "listing": cards.cards(db, [listing])[0],
        "status": listing.status,
        "pickup": {
            "lat": listing.lat,
            "lng": listing.lng,
            "address_note": listing.address_note,
        },
        "chain_valid": custody.chain_is_valid(db, listing.id),
        "events": events,
        "takers": [
            {
                "claim_id": claim.id,
                "record_no": claim.record_no,
                "person": then.get(str(claim.id)) or _person_now(user),
                "quantity": claim.quantity,
                "state": claim.state,
                "completed_at": claim.completed_at,
                "method": claim.method,
                "strength": claim.strength,
            }
            for claim, user in claims
        ],
        "reports": reports.describe(db, db.scalars(about).all()),
    }


def _person_now(user: User) -> dict[str, Any]:
    name = f"{user.first_name} {user.last_name}".strip()
    return {"user_id": user.id, "name": name, "alias": user.alias, "phone": user.phone}


def of_claim(db: Session, claim_id: uuid.UUID) -> dict[str, Any]:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise AppError("NOT_FOUND")
    return of_listing(db, claim.listing_id)


def of_party(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    provider_id: uuid.UUID | None,
    since: datetime | None,
    before: datetime | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    """Every event a person or a business took part in, newest first."""
    query = select(CustodyEvent).order_by(CustodyEvent.id.desc()).limit(limit + 1)
    if user_id:
        query = query.where(
            or_(
                CustodyEvent.actor_id == user_id,
                CustodyEvent.giver_id == user_id,
                CustodyEvent.receiver_id == user_id,
            )
        )
    if provider_id:
        query = query.where(CustodyEvent.provider_id == provider_id)
    if since:
        query = query.where(CustodyEvent.occurred_at >= since)
    if before:
        query = query.where(CustodyEvent.occurred_at < before)
    after = decode_cursor(cursor, int)
    if after:
        query = query.where(CustodyEvent.id < after[0])
    result = page(list(db.scalars(query).all()), limit, lambda row: encode_cursor(row.id))
    result["items"] = describe(db, result["items"])
    return result


def describe(db: Session, rows: Iterable[CustodyEvent]) -> list[dict[str, Any]]:
    """The contract's ``CustodyEvent``, with people as they were named at the time."""
    bodies = [(row, json.loads(row.body)) for row in rows]
    parties = {
        uuid.UUID(body[side]["party_id"])
        for _, body in bodies
        for side in ("actor", "giver", "receiver")
        if body[side]
    }
    people = {
        str(person.id): {
            "user_id": person.user_id,
            "name": f"{person.first_name} {person.last_name}".strip(),
            "alias": person.alias,
            "phone": person.phone,
        }
        for person in db.scalars(select(PartySnapshot).where(PartySnapshot.id.in_(parties)))
    }

    def person(ref: dict[str, str] | None) -> dict[str, Any] | None:
        if ref is None:
            return None
        gone = {"user_id": uuid.UUID(ref["user_id"]), "name": "", "alias": None, "phone": None}
        return people.get(ref["party_id"], gone)

    return [
        {
            "id": row.id,
            "seq": row.seq,
            "event": row.event,
            "listing_id": row.listing_id,
            "claim_id": body["claim_id"],
            "record_no": body["record_no"],
            "actor": person(body["actor"]),
            "giver": person(body["giver"]),
            "provider": body["provider"],
            "receiver": person(body["receiver"]),
            "quantity": body["quantity"],
            "method": body["method"],
            "strength": body["strength"],
            "by_delegate": body["by_delegate"],
            "distance_m": body["distance_m"],
            "detail": body["detail"],
            "occurred_at": row.occurred_at,
            "recorded_at": row.recorded_at,
        }
        for row, body in bodies
    ]
