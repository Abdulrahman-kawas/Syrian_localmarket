"""Asking for food, answering, and looking at a claim (docs/CONTRACT.md section 7)."""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, delete, func, or_, select, text, tuple_, update
from sqlalchemy.orm import Session

from app.core import clock, proof
from app.core.config import settings
from app.core.errors import AppError, invalid
from app.core.ids import uuid7
from app.core.pages import decode_cursor, encode_cursor, page
from app.core.text import normalize_phone
from app.core.types import ts
from app.geo import distance_km
from app.models import Carrier, Claim, Conversation, Invoice, Listing, Provider, User, Wait
from app.reference import INDIVIDUAL, LIVE_STATES
from app.schemas.claims import ClaimIn, ReportIn
from app.schemas.common import DeviceLocation
from app.services import (
    blocks,
    cards,
    carriers,
    custody,
    invoices,
    lifecycle,
    media,
    providers,
    trust,
)
from app.services.notices import member_ids, notify

MAX_LIVE = 3
TYPE_TRIES = 5
CODE_TRIES_BEFORE_LOCK = 5
CODE_TRIES = 10
AFTERWARDS = timedelta(hours=48)
ILL_WINDOW = timedelta(days=7)
ABSENT_WINDOW = timedelta(days=30)
_RECORD_LETTERS = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


# --- May I claim it? ----------------------------------------------------------
def obstacle(db: Session, user: User, listing: Listing, *, quantity: int) -> AppError | None:
    """The first reason why this person cannot claim now, in the order of section 7."""
    now = clock.utcnow()
    if providers.role_in(db, listing.provider_id, user) is not None:
        return AppError("OWN_LISTING")
    if listing.provider_id in blocks.hidden_from(db, user):
        return AppError("BLOCKED")
    status = lifecycle.status_now(listing.status, listing.pickup_end, now)
    if status not in ("active", "reserved", "sold_out"):
        return AppError("LISTING_CLOSED", status=status)
    return (
        _personal_obstacle(db, user, listing, now)
        or _food_sharing_obstacle(db, user, listing, now)
        or _stock_obstacle(db, user, listing, quantity)
    )


def _personal_obstacle(db: Session, user: User, listing: Listing, now: datetime) -> AppError | None:
    mine = db.execute(
        select(
            Claim.id, Claim.is_free, Claim.state, Claim.listing_id, Claim.quantity, Claim.sent_at
        )
        .where(
            Claim.claimant_id == user.id,
            or_(
                Claim.state.in_(LIVE_STATES),
                (Claim.listing_id == listing.id) & (Claim.state == "completed"),
            ),
        )
        .order_by(Claim.id.desc())
    ).all()
    here = [row for row in mine if row.listing_id == listing.id]
    # What a company is bringing waits for nobody, so it keeps nobody from the next one.
    live = [row for row in mine if row.state in LIVE_STATES and row.sent_at is None]
    free = listing.offer_type == "free"
    if here and free:
        return AppError("ALREADY_CLAIMED", claim_id=str(here[0].id))
    allowance = listing.max_per_person
    if here and allowance is not None and sum(row.quantity for row in here) >= allowance:
        return AppError("ALREADY_CLAIMED", claim_id=str(here[0].id))
    open_free = next((row for row in live if row.is_free), None)
    if free and open_free:
        return AppError("FREE_LIMIT", claim_id=str(open_free.id))
    if len(live) >= MAX_LIVE:
        return AppError("CLAIM_LIMIT", max=MAX_LIVE)
    if free and user.free_paused_until and user.free_paused_until > now:
        return AppError("FREE_PAUSED", until=ts(user.free_paused_until))
    paused = user.home_claims_paused_until
    if listing.provider_kind == INDIVIDUAL and paused and paused > now:
        return AppError("HOME_CLAIMS_PAUSED", until=ts(paused))
    return None


def _food_sharing_obstacle(
    db: Session, user: User, listing: Listing, now: datetime
) -> AppError | None:
    """Whoever ate free today waits until others had half an hour to see the offer."""
    if listing.offer_type != "free" or not settings.free_cooldown_hours:
        return None
    opens = listing.created_at + timedelta(minutes=settings.free_cooldown_waiver_minutes)
    if opens <= now:
        return None
    recent = db.scalar(
        select(Claim.id)
        .where(
            Claim.claimant_id == user.id,
            Claim.is_free,
            Claim.state == "completed",
            Claim.disputed_at.is_(None),
            Claim.completed_at > now - timedelta(hours=settings.free_cooldown_hours),
        )
        .limit(1)
    )
    return AppError("FREE_COOLDOWN", available_at=ts(opens)) if recent else None


def _stock_obstacle(db: Session, user: User, listing: Listing, quantity: int) -> AppError | None:
    if listing.available <= 0:
        return AppError("ALREADY_TAKEN")
    available = listing.available
    if listing.max_per_person is not None:
        taken = db.scalar(
            select(func.coalesce(func.sum(Claim.quantity), 0)).where(
                Claim.listing_id == listing.id,
                Claim.claimant_id == user.id,
                Claim.state.in_((*LIVE_STATES, "completed")),
            )
        )
        available = min(available, listing.max_per_person - int(taken or 0))
    if quantity > available:
        return AppError("NOT_ENOUGH_LEFT", available=available)
    return None


def until(block: AppError) -> datetime | None:
    """When an obstacle goes away by itself, if it does."""
    moment = block.details.get("until") or block.details.get("available_at")
    return datetime.fromisoformat(moment) if moment else None


# --- Overdue claims -----------------------------------------------------------
def settle(db: Session, user: User, provider_ids: Sequence[uuid.UUID] = ()) -> None:
    """Expire this person's overdue claims now, in case no worker is running."""
    late = db.scalars(
        select(Claim.listing_id)
        .where(
            Claim.state.in_(LIVE_STATES),
            Claim.due_at <= clock.utcnow(),
            or_(Claim.claimant_id == user.id, Claim.provider_id.in_(provider_ids)),
        )
        .distinct()
    ).all()
    for listing_id in late:
        lifecycle.expire_overdue(db, lifecycle.locked(db, listing_id))
        db.commit()


# --- Claiming -----------------------------------------------------------------
def _by_key(db: Session, user: User, key: uuid.UUID) -> Claim | None:
    return db.scalars(
        select(Claim).where(Claim.claimant_id == user.id, Claim.idempotency_key == key)
    ).first()


def create(
    db: Session, user: User, data: ClaimIn, key: uuid.UUID, device_id: uuid.UUID | None
) -> dict[str, Any]:
    if done := _by_key(db, user, key):
        return view(db, done, user)
    settle(db, user)
    # One claim request per person at a time, so the limits below cannot be raced. Taken
    # before any row lock and by nobody else, so it can never be part of a deadlock.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:u, 1))"), {"u": str(user.id)})
    if done := _by_key(db, user, key):
        return view(db, done, user)
    listing = lifecycle.locked(db, data.listing_id)
    lifecycle.expire_overdue(db, listing)
    db.refresh(user)
    if listing.offer_type == "free" and data.quantity != 1:
        raise invalid("quantity", "one portion per person")
    carrier, to = _way(db, listing, data)
    problem = obstacle(db, user, listing, quantity=data.quantity)
    if problem:
        db.commit()  # keeps whatever just expired
        raise problem
    claim = reserve(
        db,
        listing,
        user,
        quantity=data.quantity,
        delivery=to,
        carrier=carrier,
        key=key,
        device_id=device_id,
    )
    db.commit()
    return view(db, claim, user)


def reserve(
    db: Session,
    listing: Listing,
    user: User,
    *,
    quantity: int,
    delivery: dict[str, Any] | None = None,
    carrier: Carrier | None = None,
    key: uuid.UUID | None = None,
    device_id: uuid.UUID | None = None,
    turn: bool = False,
) -> Claim:
    """Nothing stands in the way any more. The caller holds the locks on the person and on
    the listing, and commits. ``turn``: they waited in line for it, so they are told, and a
    turn that came while nobody was looking is no broken promise (section 24)."""
    now = clock.utcnow()
    free = listing.offer_type == "free"
    claim = Claim(
        id=uuid7(),
        record_no=_record_no(db, listing),
        listing_id=listing.id,
        provider_id=listing.provider_id,
        claimant_id=user.id,
        idempotency_key=key,
        device_id=device_id,
        is_free=free,
        unit_no=free_unit(db, listing) if free else None,
        quantity=quantity,
        total_price=_total(listing, quantity, delivery),
        delivery=delivery,
        carrier_id=carrier.id if carrier else None,
        no_show_excused=turn,
        created_at=now,
    )
    if listing.auto_accept:
        lifecycle.start_hold(listing, claim, now)
    else:
        claim.state = "awaiting_giver"
        claim.accept_by = claim.due_at = lifecycle.accept_deadline(listing, now)
    if carrier:
        lifecycle.in_time(claim, carriers.last_day_out(listing, carrier))
    db.add(claim)
    db.flush()
    _continue_talk(db, claim)
    db.execute(delete(Wait).where(Wait.listing_id == listing.id, Wait.user_id == user.id))
    listing.qty_reserved += claim.quantity
    lifecycle.refresh_status(listing)
    giver = lifecycle.household_giver(db, listing)
    detail: dict[str, Any] = {"from_line": True} if turn else {}
    if carrier:
        detail["company"] = carrier.name_ar
    custody.record(
        db,
        listing,
        "claimed",
        claim=claim,
        actor=None if turn else user,
        giver=giver,
        receiver=user,
        **detail,
    )
    if giver and claim.accepted_at and carrier is None:
        custody.record(db, listing, "address_released", claim=claim, giver=giver, receiver=user)
    notify(
        db,
        member_ids(db, listing.provider_id),
        "claim_new" if claim.accepted_at else "claim_awaiting",
        claim_id=claim.id,
        listing_id=listing.id,
        title=listing.title,
        name=user.shown_name,
        until=ts(claim.accept_by) if claim.accept_by else None,
    )
    if turn:
        notify(
            db,
            [user.id],
            "turn_ready",
            **_about(claim, listing),
            state=claim.state,
            until=ts(claim.hold_expires_at) if claim.hold_expires_at else None,
        )
    return claim


def _way(
    db: Session, listing: Listing, data: ClaimIn
) -> tuple[Carrier | None, dict[str, Any] | None]:
    """How it gets to them: with a company, brought by the giver, or they come for it."""
    from app.services import shipping  # it needs this module itself

    if data.shipping is None:
        return None, _delivery(listing, data)
    if data.delivery is not None:
        raise invalid("shipping", "either the giver brings it or a company does")
    return shipping.order(db, listing, data.shipping)


def _delivery(listing: Listing, data: ClaimIn) -> dict[str, Any] | None:
    """Where the giver brings it, checked. None when it is picked up."""
    if data.delivery is None:
        if listing.delivery and not listing.delivery["pickup"]:
            raise invalid("delivery", "this offer is only brought to an address")
        return None
    if listing.delivery is None:
        raise invalid("delivery", "this offer is only picked up")
    address = data.delivery.address
    if not (address.street or address.landmark):
        raise invalid("delivery.address", "a street or something near it")
    phone = normalize_phone(data.delivery.phone)
    if phone is None:
        raise invalid("delivery.phone", "not a phone number")
    return {
        "address": {name: value or None for name, value in address.model_dump().items()},
        "phone": phone,
        "fee": listing.delivery["fee"],
    }


def _total(listing: Listing, quantity: int, delivery: dict[str, Any] | None) -> Decimal | None:
    """What is paid by hand: the goods, and the way when it is brought."""
    goods = (listing.price or Decimal(0)) * quantity
    way = Decimal(delivery["fee"]) if delivery else Decimal(0)
    return None if listing.price is None and not way else goods + way


def _continue_talk(db: Session, claim: Claim) -> None:
    """An existing conversation goes on with the newest claim of its receiver."""
    db.execute(
        update(Conversation)
        .where(
            Conversation.listing_id == claim.listing_id,
            Conversation.receiver_id == claim.claimant_id,
        )
        .values(claim_id=claim.id)
    )


def free_unit(db: Session, listing: Listing) -> int:
    """The smallest portion number nobody holds. The listing row is locked."""
    db.flush()
    used = set(
        db.scalars(
            select(Claim.unit_no).where(
                Claim.listing_id == listing.id,
                Claim.is_free,
                Claim.state.in_((*LIVE_STATES, "completed")),
            )
        )
    )
    return next(n for n in range(1, len(used) + 2) if n not in used)


def _record_no(db: Session, listing: Listing) -> str:
    """Something to read out on the phone, and impossible to count up from."""
    while True:
        letters = "".join(secrets.choice(_RECORD_LETTERS) for _ in range(4))
        number = f"{listing.governorate[3:]}-{letters}-{secrets.randbelow(1000):03d}"
        if db.scalar(select(Claim.id).where(Claim.record_no == number)) is None:
            return number


# --- Reaching a claim ---------------------------------------------------------
def side_of(db: Session, claim: Claim, user: User) -> str:
    if claim.claimant_id == user.id:
        return "receiver"
    providers.require_member(db, claim.provider_id, user)
    return "giver"


def opened(db: Session, claim_id: uuid.UUID, user: User) -> tuple[Listing, Claim, str]:
    """Lock a claim for a change, after ending it if its time is over."""
    listing, claim = lifecycle.locked_claim(db, claim_id)
    side = side_of(db, claim, user)
    if claim.due_at and claim.due_at <= clock.utcnow():
        lifecycle.expire_overdue(db, listing)
        db.commit()
        listing, claim = lifecycle.locked_claim(db, claim_id)
    return listing, claim, side


def _wrong_state(claim: Claim) -> AppError:
    return AppError("INVALID_STATE", state=claim.state)


def _about(claim: Claim, listing: Listing) -> dict[str, object]:
    return {"claim_id": claim.id, "listing_id": listing.id, "title": listing.title}


# --- The giver answers --------------------------------------------------------
def _awaiting(db: Session, claim_id: uuid.UUID, user: User) -> tuple[Listing, Claim]:
    listing, claim, _ = opened(db, claim_id, user)
    providers.require_member(db, claim.provider_id, user)
    if claim.state == "expired" and claim.end_reason == "giver_silent":
        raise AppError("HOLD_EXPIRED")
    if claim.state != "awaiting_giver":
        raise _wrong_state(claim)
    listing.silent_count = 0
    return listing, claim


def accept(db: Session, claim_id: uuid.UUID, user: User) -> dict[str, Any]:
    listing, claim = _awaiting(db, claim_id, user)
    lifecycle.start_hold(listing, claim, clock.utcnow())
    receiver = lifecycle.receiver_of(db, claim)
    custody.record(db, listing, "accepted", claim=claim, actor=user, giver=user, receiver=receiver)
    if claim.carrier_id:
        carrier = db.get_one(Carrier, claim.carrier_id)
        lifecycle.in_time(claim, carriers.last_day_out(listing, carrier))
    else:
        custody.record(db, listing, "address_released", claim=claim, giver=user, receiver=receiver)
    notify(
        db,
        [claim.claimant_id],
        "claim_accepted",
        **_about(claim, listing),
        until=ts(claim.hold_expires_at) if claim.hold_expires_at else None,
    )
    db.commit()
    return view(db, claim, user)


def decline(db: Session, claim_id: uuid.UUID, user: User) -> dict[str, Any]:
    listing, claim = _awaiting(db, claim_id, user)
    lifecycle.cancel(
        db,
        listing,
        claim,
        "giver_declined",
        actor=user,
        event="declined",
        tell=[claim.claimant_id],
        notice="claim_declined",
    )
    lifecycle.next_in_line(db, listing)
    db.commit()
    return view(db, claim, user)


# --- Either side --------------------------------------------------------------
def cancel(db: Session, claim_id: uuid.UUID, user: User, reason: str | None) -> dict[str, Any]:
    listing, claim, side = opened(db, claim_id, user)
    if side == "giver" and len(reason or "") < 2:
        raise invalid("reason", "tell the other person why, in 2 to 200 characters")
    if claim.state not in LIVE_STATES:
        raise _wrong_state(claim)
    if claim.sent_at:
        raise AppError("ALREADY_SENT")
    tell = [claim.claimant_id] if side == "giver" else member_ids(db, listing.provider_id)
    detail = {"note": reason} if reason else {}
    lifecycle.cancel(db, listing, claim, f"{side}_cancelled", actor=user, tell=tell, **detail)
    learned = claim.accepted_at and claim.carrier_id is None
    if side == "receiver" and learned and listing.provider_kind == INDIVIDUAL:
        lifecycle.note_address_harvest(db, user.id)
    lifecycle.next_in_line(db, listing)
    db.commit()
    return view(db, claim, user)


def share_phone(db: Session, claim_id: uuid.UUID, user: User, on: bool) -> dict[str, Any]:
    listing, claim, side = opened(db, claim_id, user)
    if claim.state not in (*LIVE_STATES, "completed"):
        raise _wrong_state(claim)
    if on and user.phone is None:
        raise invalid("phone", "add your phone number first")
    if side == "receiver":
        claim.receiver_phone_shared = on
    elif on:
        claim.giver_phone_of = user.id
    elif claim.giver_phone_of == user.id:
        claim.giver_phone_of = None
    custody.record(
        db,
        listing,
        "phone_shared",
        claim=claim,
        actor=user,
        giver=user if side == "giver" else lifecycle.household_giver(db, listing),
        receiver=lifecycle.receiver_of(db, claim),
        on=on,
        side=side,
    )
    db.commit()
    return view(db, claim, user)


def giver_absent(
    db: Session, claim_id: uuid.UUID, user: User, where: DeviceLocation | None
) -> dict[str, Any]:
    """The receiver stands at the door and nobody is there. Never a strike for them."""
    listing, claim, side = opened(db, claim_id, user)
    if side != "receiver":
        raise AppError("FORBIDDEN")
    now = clock.utcnow()
    if claim.state != "reserved" or now < listing.pickup_start or claim.carrier_id:
        raise _wrong_state(claim)
    givers = member_ids(db, listing.provider_id)
    lifecycle.cancel(
        db,
        listing,
        claim,
        "giver_absent",
        actor=user,
        event="giver_absent",
        tell=givers,
        notice="giver_absent",
        distance_m=distance_to_pickup(listing, where),
    )
    if listing.provider_kind == INDIVIDUAL and listing.status == "active":
        listing.status = "paused"
        notify(db, givers, "listing_paused", listing_id=listing.id, title=listing.title)
    db.flush()
    times = db.scalar(
        select(func.count()).where(
            Claim.provider_id == listing.provider_id,
            Claim.end_reason == "giver_absent",
            Claim.closed_at > now - ABSENT_WINDOW,
        )
    )
    if times and times >= 2:
        owner_id = db.get_one(Provider, listing.provider_id).owner_id
        lifecycle.open_report(
            db, "giver_absent_repeat", listing=listing, claim=claim, against_id=owner_id
        )
    db.commit()
    return view(db, claim, user)


def distance_to_pickup(listing: Listing, where: DeviceLocation | None) -> int | None:
    """The only thing kept of a phone's position."""
    if where is None:
        return None
    return round(distance_km(where.lat, where.lng, listing.lat, listing.lng) * 1000)


# --- Reports ------------------------------------------------------------------
def report(db: Session, claim_id: uuid.UUID, user: User, data: ReportIn) -> dict[str, Any]:
    listing, claim, side = opened(db, claim_id, user)
    now = clock.utcnow()
    if data.kind == "ill" and (side != "receiver" or claim.state != "completed"):
        raise _wrong_state(claim)
    window = ILL_WINDOW if data.kind == "ill" else AFTERWARDS
    if claim.closed_at and claim.closed_at + window <= now:
        raise _wrong_state(claim)
    owner_id = db.get_one(Provider, listing.provider_id).owner_id
    made = lifecycle.open_report(
        db,
        data.kind,
        listing=listing,
        claim=claim,
        reporter=user,
        against_id=owner_id if side == "receiver" else claim.claimant_id,
        note=data.note,
        media_ids=media.check_usable(db, user, data.media_ids),
    )
    custody.record(
        db,
        listing,
        "reported",
        claim=claim,
        actor=user,
        receiver=lifecycle.receiver_of(db, claim),
        kind=data.kind,
        report_id=str(made.id),
    )
    if data.kind == "ill":
        # At once and without an administrator: a false alarm can be cleared later.
        lifecycle.freeze(db, listing, user, "ill")
        others = lifecycle.recent_takers(db, listing, but=user.id)
        notify(db, others, "food_hold", listing_id=listing.id)
        custody.record(db, listing, "takers_notified", kind="food_hold", people=len(others))
    db.commit()
    return {"id": made.id}


# --- Looking ------------------------------------------------------------------
def get(db: Session, claim_id: uuid.UUID, user: User) -> dict[str, Any]:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise AppError("NOT_FOUND")
    side_of(db, claim, user)
    if claim.due_at and claim.due_at <= clock.utcnow():
        lifecycle.expire_overdue(db, lifecycle.locked(db, claim.listing_id))
        db.commit()
    return view(db, claim, user)


def search(
    db: Session,
    user: User,
    role: str,
    state: str,
    provider_id: uuid.UUID | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    if role == "giver":
        if provider_id:
            providers.require_member(db, provider_id, user)
        own = [provider_id] if provider_id else providers.ids_of(db, user)
        whose = and_(Claim.provider_id.in_(own), Claim.claimant_id != user.id)
        settle(db, user, own)
    else:
        whose = Claim.claimant_id == user.id
        if provider_id:
            whose = and_(whose, Claim.provider_id == provider_id)
        settle(db, user)
    is_open = or_(
        Claim.state.in_(LIVE_STATES),
        func.coalesce((Claim.confirm_side == role) & (Claim.confirm_by > clock.utcnow()), False),
    )
    query = select(Claim).where(whose, is_open if state == "open" else ~is_open)
    after = decode_cursor(cursor, datetime, uuid.UUID)
    if state == "open":
        deadline = case(
            (Claim.state == "awaiting_giver", Claim.accept_by),
            (Claim.state == "reserved", Claim.hold_expires_at),
            else_=Claim.confirm_by,
        )
        query = query.add_columns(deadline.label("place")).order_by(deadline, Claim.id)
        if after:
            query = query.where(tuple_(deadline, Claim.id) > tuple_(*after))
    else:
        query = query.add_columns(Claim.created_at.label("place")).order_by(
            Claim.created_at.desc(), Claim.id.desc()
        )
        if after:
            query = query.where(tuple_(Claim.created_at, Claim.id) < tuple_(*after))
    rows = db.execute(query.limit(limit + 1)).all()
    result = page(list(rows), limit, lambda row: encode_cursor(row.place, row.Claim.id))
    result["items"] = views(db, [row.Claim for row in result["items"]], user)
    return result


def view(db: Session, claim: Claim, user: User) -> dict[str, Any]:
    return views(db, [claim], user)[0]


def views(db: Session, claims: list[Claim], user: User) -> list[dict[str, Any]]:
    """The contract's ``Claim`` for one side. Loads everything in a fixed number of reads."""
    if not claims:
        return []

    def rows_by_id(model: Any, ids: set[uuid.UUID]) -> dict[uuid.UUID, Any]:
        return {row.id: row for row in db.scalars(select(model).where(model.id.in_(ids)))}

    listings = rows_by_id(Listing, {c.listing_id for c in claims})
    shown = dict(zip(listings, cards.cards(db, list(listings.values())), strict=True))
    owners = rows_by_id(Provider, {c.provider_id for c in claims})
    named = {c.claimant_id for c in claims} | {p.owner_id for p in owners.values()}
    named |= {i for c in claims for i in (c.handed_by, c.giver_phone_of) if i}
    people = rows_by_id(User, named)
    sending = {c.carrier_id for c in claims if c.carrier_id}
    companies = rows_by_id(Carrier, sending) if sending else {}
    pickups = {
        row.claimant_id: row.done
        for row in db.execute(
            select(Claim.claimant_id, func.count().label("done"))
            .where(
                Claim.claimant_id.in_({c.claimant_id for c in claims}),
                Claim.state == "completed",
                Claim.disputed_at.is_(None),
            )
            .group_by(Claim.claimant_id)
        )
    }
    talks = {
        (row.listing_id, row.receiver_id): row.id
        for row in db.execute(
            select(Conversation.id, Conversation.listing_id, Conversation.receiver_id).where(
                Conversation.listing_id.in_(set(listings)),
                Conversation.receiver_id.in_({c.claimant_id for c in claims}),
            )
        )
    }
    paid_for = [c.id for c in claims if c.state == "completed" and c.total_price]
    sheets = invoices.refs(db, Invoice.claim_id, paid_for)
    asking = {c.claimant_id for c in claims if c.claimant_id != user.id}
    takers = trust.of_takers(db, [people[person_id] for person_id in asking])
    absences = trust.no_shows(
        db,
        {c.claimant_id for c in claims if c.claimant_id != user.id and c.state == "awaiting_giver"},
    )
    return [
        _view(
            claim,
            user,
            listing=listings[claim.listing_id],
            card=shown[claim.listing_id],
            provider=owners[claim.provider_id],
            people=people,
            pickups=pickups.get(claim.claimant_id, 0),
            taker=takers.get(claim.claimant_id),
            absences=absences.get(claim.claimant_id, 0),
            conversation_id=talks.get((claim.listing_id, claim.claimant_id)),
            invoice=sheets.get(claim.id),
            carrier=companies[claim.carrier_id] if claim.carrier_id else None,
        )
        for claim in claims
    ]


def _view(
    claim: Claim,
    user: User,
    *,
    listing: Listing,
    card: dict[str, Any],
    provider: Provider,
    people: dict[uuid.UUID, User],
    pickups: int,
    taker: dict[str, Any] | None,
    absences: int,
    conversation_id: uuid.UUID | None,
    invoice: dict[str, Any] | None,
    carrier: Carrier | None,
) -> dict[str, Any]:
    now = clock.utcnow()
    receiving = claim.claimant_id == user.id
    waiting = claim.state == "reserved" and claim.sent_at is None
    to = _brought_to(claim, now, receiving=receiving)
    return {
        "id": claim.id,
        "record_no": claim.record_no,
        "role": "receiver" if receiving else "giver",
        "state": claim.state,
        "end_reason": claim.end_reason,
        "quantity": claim.quantity,
        "is_free": claim.is_free,
        "total_price": claim.total_price,
        "created_at": claim.created_at,
        "accept_by": claim.accept_by,
        "accepted_at": claim.accepted_at,
        "hold_expires_at": claim.hold_expires_at,
        "server_time": now,
        "listing": card,
        "provider": {"id": provider.id, "name": provider.name, "kind": provider.kind},
        "counterparty": (
            _giver_side(claim, provider, people)
            if receiving
            else {
                **_receiver_side(claim, people, pickups),
                "trust": taker,
                "no_shows_90d": absences if claim.state == "awaiting_giver" else None,
            }
        ),
        "my_phone_shared": (
            claim.receiver_phone_shared if receiving else claim.giver_phone_of == user.id
        ),
        "pickup": _pickup(claim, listing, now),
        "delivery": to and {name: to[name] for name in ("address", "phone", "fee")},
        "shipping": _shipping(claim, listing, carrier, to) if carrier else None,
        "proof_kit": _proof_kit(claim) if receiving and waiting else None,
        "proof": {
            "tap_allowed": not claim.tap_used,
            "type_attempts_left": max(0, TYPE_TRIES - claim.type_fails),
            "code_attempts_left": code_attempts_left(claim, now),
            "code_locked_until": (
                claim.code_locked_until
                if claim.code_locked_until and claim.code_locked_until > now
                else None
            ),
        },
        "handover": _handover(claim, people, now, receiving=receiving),
        "invoice": invoice,
        "conversation_id": conversation_id,
        "can_report_until": claim.closed_at + AFTERWARDS if claim.closed_at else None,
    }


def _still_connected(claim: Claim) -> bool:
    return claim.state in (*LIVE_STATES, "completed")


def _giver_side(claim: Claim, provider: Provider, people: dict[uuid.UUID, User]) -> dict[str, Any]:
    home = provider.kind == INDIVIDUAL
    phone = provider.phone if provider.phone_public and not home else None
    if phone is None and claim.giver_phone_of and _still_connected(claim):
        phone = people[claim.giver_phone_of].phone
    released = home and claim.accepted_at is not None
    return {
        "first_name": people[provider.owner_id].shown_name if released else None,
        "completed_count": provider.handovers_count,
        "phone": phone,
        "trust": trust.of_provider(provider, people[provider.owner_id]),
        "no_shows_90d": None,
    }


def _receiver_side(claim: Claim, people: dict[uuid.UUID, User], pickups: int) -> dict[str, Any]:
    person = people[claim.claimant_id]
    shared = claim.receiver_phone_shared and _still_connected(claim)
    return {
        "first_name": person.shown_name,
        "completed_count": pickups,
        "phone": person.phone if shared else None,
    }


def _brought_to(claim: Claim, now: datetime, *, receiving: bool) -> dict[str, Any] | None:
    """The receiver's address is lent for the delivery, not given away. Before agreeing, a
    home sees the street, to know how far it is, and neither the door nor the number."""
    over = claim.closed_at is not None and claim.closed_at + AFTERWARDS <= now
    if not claim.delivery or over or not _still_connected(claim):
        return None
    if receiving or claim.accepted_at:
        return claim.delivery
    near = {**claim.delivery["address"], "building": None, "floor": None}
    return {**claim.delivery, "address": near, "phone": None, "name": None}


def _shipping(
    claim: Claim, listing: Listing, carrier: Carrier, to: dict[str, Any] | None
) -> dict[str, Any]:
    kept: dict[str, Any] = to or {"governorate": None, "town": None, "office": False, "name": None}
    there = kept["governorate"]
    return {
        "carrier": carriers.view(carrier),
        "governorate": there,
        "town": kept["town"],
        "office": kept["office"],
        "name": kept["name"],
        "fee_from": carriers.fee_from(carrier, listing.governorate, there),
        "sent_at": claim.sent_at,
        "ref": claim.sent_ref,
    }


def _pickup(claim: Claim, listing: Listing, now: datetime) -> dict[str, Any] | None:
    """A private address is lent for the pickup, not given away."""
    if listing.private_place:
        if claim.carrier_id:
            return None  # a company fetches it, and nobody else needs to know from where
        recent = claim.completed_at is not None and claim.completed_at + AFTERWARDS > now
        if claim.state != "reserved" and not (claim.state == "completed" and recent):
            return None
    return {
        "place": listing.pickup_place,
        "lat": listing.lat,
        "lng": listing.lng,
        "address": listing.address,
        "address_note": listing.address_note,
        "phone": listing.contact_phone,
        "keeper": (
            {"name": listing.keeper["name"], "phone": listing.keeper["phone"]}
            if listing.keeper
            else None
        ),
    }


def _proof_kit(claim: Claim) -> dict[str, str]:
    assert claim.hold_expires_at
    body = proof.qr_body(
        settings.qr_signing_kid,
        claim.id,
        claim.listing_id,
        claim.quantity,
        int(claim.hold_expires_at.timestamp()),
    )
    return {
        "live_key": proof.b64url(proof.live_key(claim.id)),
        "qr_token": proof.b64url(proof.qr_token(body)),
        "pickup_code": proof.pickup_code(claim.id),
    }


def code_attempts_left(claim: Claim, now: datetime) -> int:
    """Tries until the next lock, or until the code is switched off for good."""
    if claim.code_locked_until and claim.code_locked_until > now:
        return 0
    limit = CODE_TRIES_BEFORE_LOCK if claim.code_fails < CODE_TRIES_BEFORE_LOCK else CODE_TRIES
    return max(0, limit - claim.code_fails)


def _colleague(person: User) -> str:
    return person.alias or f"{person.first_name} {person.last_name}".strip()


def _handover(
    claim: Claim, people: dict[uuid.UUID, User], now: datetime, *, receiving: bool
) -> dict[str, Any] | None:
    if claim.state != "completed":
        return None
    handler = people.get(claim.handed_by) if claim.handed_by and not receiving else None
    waiting = claim.confirm_by is not None and claim.confirm_by > now
    return {
        "method": claim.method,
        "strength": claim.strength,
        "by_delegate": bool(claim.by_delegate),
        "occurred_at": claim.occurred_at,
        "completed_at": claim.completed_at,
        "handed_by_name": _colleague(handler) if handler else None,
        "needs_my_confirmation": waiting
        and claim.confirm_side == ("receiver" if receiving else "giver"),
        "confirm_by": claim.confirm_by if claim.confirm_side else None,
        "confirmed_at": claim.confirmed_at,
        "disputed_at": claim.disputed_at,
    }
