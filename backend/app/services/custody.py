"""Who gave what to whom: one append-only, hash-linked chain per listing.

Every write happens while the listing row is locked, so a chain never forks. The text in
``body`` is what is hashed; ``chain_is_valid`` recomputes it and also compares it with the
columns beside it and with the people it names.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.ids import uuid7
from app.core.types import ts
from app.models import Claim, CustodyEvent, Listing, PartySnapshot, User

_START = bytes(32)


def _digest(salt: bytes, person: User | PartySnapshot) -> bytes:
    fields = [person.first_name, person.last_name, person.phone, person.email]
    if person.alias is not None:
        # Added only when there is one, so that every older snapshot keeps its digest.
        fields.append(person.alias)
    text = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    return hmac.new(salt, text.encode(), hashlib.sha256).digest()


def _party(db: Session, person: User | None) -> dict[str, str] | None:
    """Reference to a snapshot of the person as they are now; a new row on every change."""
    if person is None:
        return None
    latest = db.scalars(
        select(PartySnapshot)
        .where(PartySnapshot.user_id == person.id)
        .order_by(PartySnapshot.id.desc())
        .limit(1)
    ).first()
    if (
        latest is None
        or latest.salt is None
        or not hmac.compare_digest(latest.digest, _digest(latest.salt, person))
    ):
        salt = secrets.token_bytes(16)
        latest = PartySnapshot(
            id=uuid7(),
            user_id=person.id,
            first_name=person.first_name,
            last_name=person.last_name,
            alias=person.alias,
            phone=person.phone,
            email=person.email,
            salt=salt,
            digest=_digest(salt, person),
            created_at=clock.utcnow(),
        )
        db.add(latest)
        db.flush()
    return {
        "user_id": str(person.id),
        "party_id": str(latest.id),
        "digest": latest.digest.hex(),
    }


def record(
    db: Session,
    listing: Listing,
    event: str,
    *,
    claim: Claim | None = None,
    actor: User | None = None,
    giver: User | None = None,
    receiver: User | None = None,
    method: str | None = None,
    strength: int | None = None,
    by_delegate: bool | None = None,
    distance_m: int | None = None,
    occurred_at: datetime | None = None,
    **detail: Any,
) -> None:
    """Add one link. The caller holds the lock on ``listing``."""
    db.flush()
    now = clock.utcnow()
    last = db.execute(
        select(CustodyEvent.seq, CustodyEvent.hash)
        .where(CustodyEvent.listing_id == listing.id)
        .order_by(CustodyEvent.seq.desc())
        .limit(1)
    ).first()
    seq, previous = (last.seq + 1, last.hash) if last else (1, _START)
    happened = occurred_at or now
    body = json.dumps(
        {
            "listing_id": str(listing.id),
            "seq": seq,
            "event": event,
            "claim_id": str(claim.id) if claim else None,
            "record_no": claim.record_no if claim else None,
            "provider": {
                "id": str(listing.provider_id),
                "name": listing.provider_name,
                "kind": listing.provider_kind,
            },
            "actor": _party(db, actor),
            "giver": _party(db, giver),
            "receiver": _party(db, receiver),
            "quantity": claim.quantity if claim else None,
            "method": method,
            "strength": strength,
            "by_delegate": by_delegate,
            "distance_m": distance_m,
            "detail": detail,
            "occurred_at": ts(happened),
            "recorded_at": ts(now),
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    db.execute(
        insert(CustodyEvent).values(
            listing_id=listing.id,
            seq=seq,
            event=event,
            claim_id=claim.id if claim else None,
            provider_id=listing.provider_id,
            actor_id=actor.id if actor else None,
            giver_id=giver.id if giver else None,
            receiver_id=receiver.id if receiver else None,
            occurred_at=happened,
            recorded_at=now,
            body=body,
            hash=hashlib.sha256(previous + body.encode()).digest(),
        )
    )


def _column_facts(row: CustodyEvent) -> tuple[Any, ...]:
    def text(value: uuid.UUID | None) -> str | None:
        return str(value) if value else None

    return (
        str(row.listing_id),
        row.seq,
        row.event,
        text(row.claim_id),
        str(row.provider_id),
        text(row.actor_id),
        text(row.giver_id),
        text(row.receiver_id),
        ts(row.occurred_at),
        ts(row.recorded_at),
    )


def _body_facts(body: dict[str, Any]) -> tuple[Any, ...]:
    def user(side: str) -> str | None:
        return body[side]["user_id"] if body[side] else None

    return (
        body["listing_id"],
        body["seq"],
        body["event"],
        body["claim_id"],
        body["provider"]["id"],
        user("actor"),
        user("giver"),
        user("receiver"),
        body["occurred_at"],
        body["recorded_at"],
    )


def chain_is_valid(db: Session, listing_id: uuid.UUID) -> bool:
    """False when any link, column or named person was altered, removed or inserted."""
    rows = db.scalars(
        select(CustodyEvent)
        .where(CustodyEvent.listing_id == listing_id)
        .order_by(CustodyEvent.seq)
        .execution_options(populate_existing=True)
    ).all()
    previous = _START
    named: dict[uuid.UUID, tuple[str, str]] = {}
    for expected_seq, row in enumerate(rows, start=1):
        if row.seq != expected_seq:
            return False
        if row.hash != hashlib.sha256(previous + row.body.encode()).digest():
            return False
        body = json.loads(row.body)
        if _column_facts(row) != _body_facts(body):
            return False
        for side in ("actor", "giver", "receiver"):
            if body[side]:
                party = body[side]
                named[uuid.UUID(party["party_id"])] = (party["user_id"], party["digest"])
        previous = row.hash
    return _people_are_unaltered(db, named)


def _people_are_unaltered(db: Session, named: dict[uuid.UUID, tuple[str, str]]) -> bool:
    found = db.scalars(
        select(PartySnapshot)
        .where(PartySnapshot.id.in_(named))
        .execution_options(populate_existing=True)
    ).all()
    if len(found) != len(named):
        return False
    for person in found:
        user_id, digest = named[person.id]
        if str(person.user_id) != user_id or person.digest.hex() != digest:
            return False
        # Without its salt (contacts erased on purpose) the digest cannot be recomputed.
        if person.salt is not None and _digest(person.salt, person) != person.digest:
            return False
    return True
