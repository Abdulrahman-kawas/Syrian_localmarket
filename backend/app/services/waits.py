"""The line for an offer that somebody else has reserved (docs/CONTRACT.md section 24).

Whoever is first gets what comes back: a reservation that was not collected, was cancelled
or declined, or portions the giver adds. Nobody has to be online for it.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, invalid
from app.models import Claim, Conversation, Listing, User, Wait
from app.reference import INDIVIDUAL
from app.services import cards, claims, lifecycle, providers, trust
from app.services.notices import member_ids, notify

MAX_LINES = 5  # one person
MAX_WAITING = 30  # one offer
_OVER = ("sold_out", "expired", "frozen", "hidden", "withdrawn")


# --- In and out ---------------------------------------------------------------
def join(db: Session, listing_id: uuid.UUID, user: User) -> dict[str, Any]:
    listing = lifecycle.locked(db, listing_id)
    lifecycle.expire_overdue(db, listing)
    db.flush()
    if _mine(db, listing, user) is None:
        problem = _refusal(db, listing, user)
        if problem:
            db.commit()  # keeps whatever just expired
            raise problem
        db.add(Wait(listing_id=listing.id, user_id=user.id))
        notify(
            db,
            member_ids(db, listing.provider_id),
            "wait_new",
            listing_id=listing.id,
            title=listing.title,
            name=user.shown_name,
        )
    db.commit()
    return of(db, [listing], user)[listing.id]


def _mine(db: Session, listing: Listing, user: User) -> Wait | None:
    return db.scalars(select(Wait).filter_by(listing_id=listing.id, user_id=user.id)).first()


def _refusal(db: Session, listing: Listing, user: User) -> AppError | None:
    problem = claims.obstacle(db, user, listing, quantity=1)
    if problem is None:
        return AppError("INVALID_STATE", "It is free, so reserve it", state=listing.status)
    if problem.code != "ALREADY_TAKEN" or listing.status != "reserved":
        return problem
    if not _can_be_collected(listing):
        # Their address would be missing when their turn comes.
        return invalid("listing_id", "this offer is only brought to an address")
    count = select(func.count()).select_from(Wait)
    if (db.scalar(count.where(Wait.listing_id == listing.id)) or 0) >= MAX_WAITING:
        return AppError("WAIT_FULL", max=MAX_WAITING)
    elsewhere = count.join(Listing).where(Wait.user_id == user.id, ~_is_over())
    if (db.scalar(elsewhere) or 0) >= MAX_LINES:
        return AppError("WAIT_LIMIT", max=MAX_LINES)
    return None


def _can_be_collected(listing: Listing) -> bool:
    return not listing.delivery or bool(listing.delivery["pickup"])


def leave(db: Session, listing_id: uuid.UUID, user: User) -> None:
    db.execute(delete(Wait).where(Wait.listing_id == listing_id, Wait.user_id == user.id))
    db.commit()


def forget(db: Session, user_id: uuid.UUID, provider_id: uuid.UUID | None = None) -> None:
    """Out of every line, or out of those of one provider. The caller commits."""
    gone = delete(Wait).where(Wait.user_id == user_id)
    if provider_id:
        theirs = select(Listing.id).where(Listing.provider_id == provider_id)
        gone = gone.where(Wait.listing_id.in_(theirs))
    db.execute(gone.execution_options(synchronize_session=False))


# --- Whose turn is it? --------------------------------------------------------
def serve(db: Session, listing: Listing) -> None:
    """Reserve what is free for whoever is first. The caller holds the lock on the listing."""
    lifecycle.refresh_status(listing)
    if listing.status != "active":
        return
    db.flush()
    people_in_line = db.scalars(
        select(User)
        .join(Wait, Wait.user_id == User.id)
        .where(Wait.listing_id == listing.id)
        .order_by(Wait.id)
    ).all()
    for person in people_in_line:
        if listing.available <= 0:
            return
        # The lock of claims.create, yet never waited for: whoever holds it may be waiting
        # for this very listing. They are claiming something at this moment, so they keep
        # their place and somebody else goes first.
        free = select(func.pg_try_advisory_xact_lock(func.hashtextextended(str(person.id), 1)))
        if not db.scalar(free):
            continue
        db.refresh(person)
        if claims.obstacle(db, person, listing, quantity=1) is None:
            claims.reserve(db, listing, person, quantity=1, turn=True)


def _is_over() -> Any:
    return or_(Listing.status.in_(_OVER), Listing.pickup_end <= clock.utcnow())


def end_over(db: Session) -> int:
    """Nothing is left to wait for: tell everybody who still stands there."""
    rows = db.execute(
        select(Wait.id, Wait.user_id, Wait.listing_id, Listing.title)
        .join(Listing, Listing.id == Wait.listing_id)
        .where(_is_over())
        .order_by(Wait.id)
        .limit(200)
        .with_for_update(of=Wait, skip_locked=True)
    ).all()
    for row in rows:
        notify(db, [row.user_id], "turn_over", listing_id=row.listing_id, title=row.title)
    db.execute(delete(Wait).where(Wait.id.in_([row.id for row in rows])))
    db.commit()
    return len(rows)


# --- Looking ------------------------------------------------------------------
def of(db: Session, listings: Sequence[Listing], viewer: User) -> dict[uuid.UUID, dict[str, Any]]:
    """For each offer: how many wait, my own place, and until when it is reserved."""
    ids = [listing.id for listing in listings]
    places: dict[uuid.UUID, list[uuid.UUID]] = {listing_id: [] for listing_id in ids}
    for row in db.execute(
        select(Wait.listing_id, Wait.user_id).where(Wait.listing_id.in_(ids)).order_by(Wait.id)
    ):
        places[row.listing_id].append(row.user_id)
    until: dict[uuid.UUID, Any] = {
        row[0]: row[1]
        for row in db.execute(
            select(Claim.listing_id, func.min(Claim.hold_expires_at))
            .where(Claim.listing_id.in_(ids), Claim.state == "reserved", Claim.sent_at.is_(None))
            .group_by(Claim.listing_id)
        )
    }
    return {
        listing.id: {
            "waiting": len(places[listing.id]),
            "place": (
                places[listing.id].index(viewer.id) + 1 if viewer.id in places[listing.id] else None
            ),
            # Of the first who may not come. A yes that is still awaited has no such time.
            "until": until.get(listing.id) if listing.available <= 0 else None,
        }
        for listing in listings
    }


def line(db: Session, listing: Listing, viewer: User, block: AppError | None) -> Any:
    """What the page of an offer says about it. None while nobody has to wait."""
    status = lifecycle.status_now(listing.status, listing.pickup_end, clock.utcnow())
    found = of(db, [listing], viewer)[listing.id]
    if status != "reserved" and found["place"] is None:
        return None
    may = (
        status == "reserved"
        and block is not None
        and block.code == "ALREADY_TAKEN"
        and found["place"] is None
        and found["waiting"] < MAX_WAITING
        and _can_be_collected(listing)
    )
    return {**found, "can_join": may}


def mine(db: Session, user: User) -> dict[str, Any]:
    """The offers I wait for, the newest first. They are few."""
    rows = db.scalars(
        select(Listing)
        .join(Wait, Wait.listing_id == Listing.id)
        .where(Wait.user_id == user.id, ~_is_over())
        .order_by(Wait.id.desc())
    ).all()
    lines = of(db, rows, user)
    return {
        "items": [
            {"listing": card, "line": {**lines[row.id], "can_join": False}}
            for card, row in zip(cards.cards(db, rows), rows, strict=True)
        ]
    }


def people(db: Session, listing_id: uuid.UUID, user: User) -> dict[str, Any]:
    """Who stands in line, for the giver. A business may write to them; a home cannot be
    written to before it agreed, and the same holds the other way round."""
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise AppError("NOT_FOUND")
    providers.require_member(db, listing.provider_id, user)
    rows = db.execute(
        select(Wait, User)
        .join(User, User.id == Wait.user_id)
        .where(Wait.listing_id == listing_id)
        .order_by(Wait.id)
    ).all()
    takers = trust.of_takers(db, [person for _, person in rows])
    talks: dict[uuid.UUID, uuid.UUID] = {
        row[0]: row[1]
        for row in db.execute(
            select(Conversation.receiver_id, Conversation.id).where(
                Conversation.listing_id == listing_id,
                Conversation.receiver_id.in_([person.id for _, person in rows]),
            )
        )
    }
    return {
        "items": [
            {
                "id": wait.id,
                "place": place,
                "first_name": person.shown_name,
                "since": wait.created_at,
                "trust": takers[person.id],
                "conversation_id": talks.get(person.id),
                "can_write": listing.provider_kind != INDIVIDUAL,
            }
            for place, (wait, person) in enumerate(rows, start=1)
        ]
    }
