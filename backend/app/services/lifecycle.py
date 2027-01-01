"""The state machine of docs/CONTRACT.md section 7: every change of a claim's state, of the
stock and of a listing's status happens here, with the listing row locked first.

Lock order everywhere: listing, claim, custody, then providers and users.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError
from app.models import Carrier, Claim, Listing, Provider, Report, User
from app.reference import INDIVIDUAL, LIVE_STATES
from app.services import custody
from app.services.notices import member_ids, notify

GRACE = timedelta(minutes=10)
FREE_HOLD_MINUTES = 60
SALE_HOLD = timedelta(hours=24)
# With a shipping company (section 31): to give it to them, and until somebody hears of it.
TO_COMPANY = timedelta(hours=48)
ON_THE_WAY = timedelta(days=7)
ACCEPT_SOON = timedelta(minutes=15)
ACCEPT_LATER = timedelta(minutes=120)
LATER = timedelta(hours=2)
SILENCES_THAT_PAUSE = 2

NO_SHOW_WINDOW = timedelta(days=30)
NO_SHOWS_THAT_PAUSE = 3
FREE_PAUSE = timedelta(days=7)
HARVEST_WINDOW = timedelta(hours=24)
HARVESTS_THAT_PAUSE = 3
HOME_PAUSE = timedelta(hours=24)

FOOD_WARNING_WINDOW = timedelta(days=7)
_STICKY = ("withdrawn", "hidden", "frozen", "paused")


# --- Locking ------------------------------------------------------------------
def locked(db: Session, listing_id: uuid.UUID) -> Listing:
    """The listing as it is now, held until this transaction ends."""
    listing = db.scalars(
        select(Listing)
        .where(Listing.id == listing_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).first()
    if listing is None:
        raise AppError("NOT_FOUND")
    return listing


def locked_claim(db: Session, claim_id: uuid.UUID) -> tuple[Listing, Claim]:
    listing_id = db.scalar(select(Claim.listing_id).where(Claim.id == claim_id))
    if listing_id is None:
        raise AppError("NOT_FOUND")
    listing = locked(db, listing_id)
    claim = db.scalars(
        select(Claim)
        .where(Claim.id == claim_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).one()
    return listing, claim


# --- Listing status -----------------------------------------------------------
def status_now(status: str, pickup_end: datetime, now: datetime) -> str:
    """What to show even when nobody updated the row since its window closed."""
    return "expired" if status not in _STICKY and pickup_end <= now else status


def refresh_status(listing: Listing) -> None:
    """Section 6, "Listing status after every change": the first rule that matches."""
    if listing.status in _STICKY:
        return
    if listing.pickup_end <= clock.utcnow():
        listing.status = "expired"
    elif listing.available > 0:
        listing.status = "active"
    elif listing.qty_reserved > 0:
        listing.status = "reserved"
    else:
        listing.status = "sold_out"


def resume(listing: Listing) -> None:
    listing.status = "active"
    refresh_status(listing)


# --- Timers -------------------------------------------------------------------
def accept_deadline(listing: Listing, now: datetime) -> datetime:
    wait = ACCEPT_LATER if listing.pickup_start - now > LATER else ACCEPT_SOON
    return min(listing.pickup_end, now + wait)


def start_hold(listing: Listing, claim: Claim, now: datetime) -> None:
    """The units are promised from here on, and a home's address is released."""
    hold = (
        timedelta(minutes=listing.hold_minutes or FREE_HOLD_MINUTES) if claim.is_free else SALE_HOLD
    )
    claim.state = "reserved"
    claim.accepted_at = now
    claim.hold_expires_at = min(listing.pickup_end, max(now, listing.pickup_start) + hold)
    if claim.carrier_id:
        # Nobody comes for it, so the hours of the pickup do not matter.
        claim.hold_expires_at = max(now, listing.pickup_start) + TO_COMPANY
    claim.due_at = claim.hold_expires_at + GRACE


def in_time(claim: Claim, latest: datetime | None) -> None:
    """A company must have it early enough to bring it before its expiry date."""
    if latest is None:
        return
    if claim.accept_by and claim.state == "awaiting_giver":
        claim.accept_by = claim.due_at = min(claim.accept_by, latest)
    elif claim.hold_expires_at and claim.hold_expires_at > latest:
        claim.hold_expires_at, claim.due_at = latest, latest + GRACE


# --- People -------------------------------------------------------------------
def receiver_of(db: Session, claim: Claim) -> User:
    return db.get_one(User, claim.claimant_id)


def household_giver(db: Session, listing: Listing) -> User | None:
    """For a home the giver is always the owner; in a business it is whoever acted."""
    if listing.provider_kind != INDIVIDUAL:
        return None
    provider = db.get_one(Provider, listing.provider_id)
    return db.get_one(User, provider.owner_id)


# --- Ending a claim without a handover ----------------------------------------
def _close(claim: Claim, state: str, reason: str, when: datetime) -> None:
    claim.state, claim.end_reason, claim.closed_at = state, reason, when
    claim.due_at = None


def cancel(
    db: Session,
    listing: Listing,
    claim: Claim,
    reason: str,
    *,
    actor: User | None,
    event: str = "cancelled",
    tell: Iterable[uuid.UUID] = (),
    notice: str = "claim_cancelled",
    **detail: Any,
) -> None:
    """Give the units back and say why."""
    _close(claim, "cancelled", reason, clock.utcnow())
    claim.cancelled_by = actor.id if actor else None
    if claim.sent_at:  # a company has it, so it counts as handed
        listing.qty_handed -= claim.quantity
    else:
        listing.qty_reserved -= claim.quantity
    refresh_status(listing)
    receiver = receiver_of(db, claim)
    giver = household_giver(db, listing)
    if giver is None and actor is not None and actor.id != receiver.id:
        giver = actor
    custody.record(
        db,
        listing,
        event,
        claim=claim,
        actor=actor,
        giver=giver,
        receiver=receiver,
        reason=reason,
        **detail,
    )
    notify(db, tell, notice, claim_id=claim.id, listing_id=listing.id, title=listing.title)


def cancel_live(
    db: Session,
    listing: Listing,
    reason: str,
    *,
    actor: User | None,
    but: uuid.UUID | None = None,
    sent: bool = False,
) -> int:
    """End every open claim on a listing and tell its receivers. ``sent``: also those a
    company is bringing."""
    claims = live_claims(db, listing.id, sent=sent)
    for claim in claims:
        if claim.id != but:
            cancel(db, listing, claim, reason, actor=actor, tell=[claim.claimant_id])
    return len(claims)


def live_claims(db: Session, listing_id: uuid.UUID, *, sent: bool = False) -> list[Claim]:
    """Those the goods are still here for. What a company has is only among them if asked."""
    here = [] if sent else [Claim.sent_at.is_(None)]
    return list(
        db.scalars(
            select(Claim)
            .where(Claim.listing_id == listing_id, Claim.state.in_(LIVE_STATES), *here)
            .order_by(Claim.id)
            .with_for_update(key_share=True)
            .execution_options(populate_existing=True)
        )
    )


def next_in_line(db: Session, listing: Listing) -> None:
    """Something may have come back: reserve it for whoever waits for it."""
    from app.services import waits  # it needs this module itself

    waits.serve(db, listing)


def expire_overdue(
    db: Session, listing: Listing, *, keep: uuid.UUID | None = None, pass_on: bool = True
) -> None:
    """Do what the worker would have done by now, so that rules never wait for it."""
    now = clock.utcnow()
    late = db.scalars(
        select(Claim)
        .where(Claim.listing_id == listing.id, Claim.state.in_(LIVE_STATES), Claim.due_at <= now)
        .order_by(Claim.due_at, Claim.id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).all()
    absent: set[uuid.UUID] = set()
    for claim in late:
        if claim.id == keep:
            continue
        if claim.sent_at:
            _not_a_word(db, listing, claim)
        elif claim.state == "awaiting_giver":
            _lapse(db, listing, claim)
        else:
            _miss(db, listing, claim)
            if claim.is_free and claim.carrier_id is None:
                absent.add(claim.claimant_id)
    refresh_status(listing)
    db.flush()
    for user_id in sorted(absent):
        pause_free_claims(db, user_id)
    if pass_on:
        next_in_line(db, listing)


def _expire(db: Session, listing: Listing, claim: Claim, reason: str) -> None:
    assert claim.due_at
    when = claim.due_at
    _close(claim, "expired", reason, when)
    listing.qty_reserved -= claim.quantity
    custody.record(
        db,
        listing,
        "expired",
        claim=claim,
        giver=household_giver(db, listing),
        receiver=receiver_of(db, claim),
        occurred_at=when,
        reason=reason,
    )


def _lapse(db: Session, listing: Listing, claim: Claim) -> None:
    """The giver never answered. Two in a row, and the offer rests until they are back."""
    _expire(db, listing, claim, "giver_silent")
    about = {"claim_id": claim.id, "listing_id": listing.id, "title": listing.title}
    notify(db, [claim.claimant_id], "claim_lapsed", **about)
    listing.silent_count += 1
    if listing.silent_count >= SILENCES_THAT_PAUSE and listing.status not in _STICKY:
        listing.status = "paused"
        givers = member_ids(db, listing.provider_id)
        notify(db, givers, "listing_paused", listing_id=listing.id, title=listing.title)


def _not_a_word(db: Session, listing: Listing, claim: Claim) -> None:
    """A company has had it for a week, and its receiver has not said anything."""
    from app.services import handover  # it needs this module itself

    handover.presume(db, listing, claim)


def _miss(db: Session, listing: Listing, claim: Claim) -> None:
    # A company never got it: that is not up to whoever waits for it.
    _expire(db, listing, claim, "not_sent" if claim.carrier_id else "receiver_no_show")
    people = [claim.claimant_id, *member_ids(db, listing.provider_id)]
    if carrier := claim.carrier_id and db.get(Carrier, claim.carrier_id):
        from app.services import shipping  # it needs this module itself

        return shipping.tell(db, listing, claim, people, carrier, "late")
    notify(
        db,
        people,
        "claim_expired",
        claim_id=claim.id,
        listing_id=listing.id,
        title=listing.title,
    )


# --- Pauses of a person -------------------------------------------------------
def no_shows(db: Session, user_id: uuid.UUID) -> int:
    """Free meals promised and not collected in the last 30 days."""
    return (
        db.scalar(
            select(func.count()).where(
                Claim.claimant_id == user_id,
                Claim.is_free,
                Claim.state == "expired",
                Claim.end_reason == "receiver_no_show",
                ~Claim.no_show_excused,
                Claim.closed_at > clock.utcnow() - NO_SHOW_WINDOW,
            )
        )
        or 0
    )


def _set_free_pause(db: Session, user_id: uuid.UUID, until: datetime | None) -> None:
    db.execute(update(User).where(User.id == user_id).values(free_paused_until=until))


def pause_free_claims(db: Session, user_id: uuid.UUID) -> None:
    """After a new no-show: the third one in 30 days starts a pause."""
    if no_shows(db, user_id) >= NO_SHOWS_THAT_PAUSE:
        _set_free_pause(db, user_id, clock.utcnow() + FREE_PAUSE)


def lift_free_pause(db: Session, user_id: uuid.UUID) -> None:
    """After a no-show turned out to be a mistake. Never makes a pause longer."""
    db.flush()
    if no_shows(db, user_id) < NO_SHOWS_THAT_PAUSE:
        _set_free_pause(db, user_id, None)


def note_address_harvest(db: Session, user_id: uuid.UUID) -> None:
    """Somebody who keeps cancelling once an address appeared is collecting addresses."""
    db.flush()
    now = clock.utcnow()
    recent = db.scalar(
        select(func.count())
        .select_from(Claim)
        .join(Listing, Listing.id == Claim.listing_id)
        .where(
            Claim.claimant_id == user_id,
            Claim.end_reason == "receiver_cancelled",
            Claim.accepted_at.is_not(None),
            Claim.closed_at > now - HARVEST_WINDOW,
            Listing.provider_kind == INDIVIDUAL,
        )
    )
    if recent and recent >= HARVESTS_THAT_PAUSE:
        db.execute(
            update(User).where(User.id == user_id).values(home_claims_paused_until=now + HOME_PAUSE)
        )


# --- Listing-wide decisions ---------------------------------------------------
def withdraw(db: Session, listing: Listing, actor: User, *, cancel_claims: bool) -> None:
    if listing.status == "withdrawn":
        return
    expire_overdue(db, listing, pass_on=False)
    live = live_claims(db, listing.id)
    if live and not cancel_claims:
        raise AppError("HAS_LIVE_CLAIMS", count=len(live))
    listing.status = "withdrawn"
    cancel_live(db, listing, "listing_withdrawn", actor=actor)
    custody.record(db, listing, "withdrawn", actor=actor)


def freeze(db: Session, listing: Listing, actor: User, reason: str) -> None:
    """Stop food that may be unsafe: nobody can claim it and open claims end."""
    if listing.status in ("frozen", "withdrawn"):  # withdrawn food is gone for good
        return
    listing.status = "frozen"
    cancel_live(db, listing, "safety_freeze", actor=actor, sent=True)
    custody.record(db, listing, "frozen", actor=actor, reason=reason)
    givers = member_ids(db, listing.provider_id)
    notify(db, givers, "listing_frozen", listing_id=listing.id, title=listing.title)


def unfreeze(db: Session, listing: Listing, actor: User, reason: str) -> None:
    if listing.status != "frozen":
        return
    resume(listing)
    custody.record(db, listing, "unfrozen", actor=actor, reason=reason)


def recent_takers(
    db: Session, listing: Listing, *, but: uuid.UUID | None = None
) -> list[uuid.UUID]:
    """Everybody who collected from this listing in the last week, or to whom a company is
    bringing something from it."""
    since = clock.utcnow() - FOOD_WARNING_WINDOW
    coming = (Claim.sent_at > since) & (Claim.end_reason.is_distinct_from("returned"))
    takers = db.scalars(
        select(Claim.claimant_id)
        .where(
            Claim.listing_id == listing.id,
            ((Claim.state == "completed") & (Claim.completed_at > since)) | coming,
        )
        .distinct()
    ).all()
    return [taker for taker in takers if taker != but]


def open_report(
    db: Session,
    kind: str,
    *,
    listing: Listing | None = None,
    claim: Claim | None = None,
    reporter: User | None = None,
    against_id: uuid.UUID | None = None,
    note: str | None = None,
    media_ids: list[uuid.UUID] | None = None,
) -> Report:
    report = Report(
        kind=kind,
        status="open",
        reporter_id=reporter.id if reporter else None,
        claim_id=claim.id if claim else None,
        listing_id=listing.id if listing else None,
        against_id=against_id,
        note=note or None,
        media_ids=media_ids or [],
    )
    db.add(report)
    db.flush()
    return report
