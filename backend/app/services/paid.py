"""One person pays a shop, and somebody else takes it (docs/CONTRACT.md section 23).

The money never comes near us: it goes from the payer to the shop, by hand or through a
service both of them already use. Each of them says here what they did, and only the shop can
say that it arrived. Then the portions become an ordinary free offer of the shop, so that
reserving, the number and the record of who gave what to whom stay exactly as they are.

Lock order: this row, then the offers in the order of app.services.lifecycle.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, or_, select, text, update
from sqlalchemy.orm import Session, aliased

from app.core import clock
from app.core.errors import AppError, invalid
from app.core.ids import uuid7
from app.core.pages import decode_cursor, encode_cursor, page
from app.models import Invoice, Listing, PaidForward, Provider, User
from app.reference import INDIVIDUAL
from app.schemas.catalog import ListingInput
from app.schemas.paid import GiftIn, PaidIn, SentIn
from app.services import blocks, invoices, lifecycle, listings, media, providers
from app.services.notices import member_ids, notify

MAX_OPEN = 5
TO_ANSWER = timedelta(days=3)
TO_PAY = timedelta(days=7)
_OPEN = ("asked", "agreed", "sent")
_Source, _Gift = aliased(Listing), aliased(Listing)


# --- Looking ------------------------------------------------------------------
def _rows(*conditions: Any) -> Any:
    return (
        select(PaidForward, Provider, User, _Source, _Gift)
        .join(Provider, Provider.id == PaidForward.provider_id)
        .join(User, User.id == PaidForward.payer_id)
        .outerjoin(_Source, _Source.id == PaidForward.listing_id)
        .outerjoin(_Gift, _Gift.id == PaidForward.gift_id)
        .where(*conditions)
    )


def _view(row: Any, side: str, invoice: dict[str, Any] | None) -> dict[str, Any]:
    paid, provider, payer, source, gift = row
    now = clock.utcnow()
    late = paid.due_at is not None and paid.due_at <= now
    state = "closed" if late else paid.state
    pays = side == "payer" and state in ("agreed", "sent")
    return {
        "id": paid.id,
        "side": side,
        "state": state,
        "end_reason": "lapsed" if late else paid.end_reason,
        "provider": {"id": provider.id, "name": provider.name, "kind": provider.kind},
        "payer_name": payer.shown_name if side == "shop" else None,
        "listing_id": paid.listing_id,
        "title": paid.title,
        "category": paid.category,
        "quantity": paid.quantity,
        "unit_label": paid.unit_label,
        "amount": paid.amount,
        "currency": "SYP",
        "note": paid.note,
        "sent_way": paid.sent_way,
        "sent_ref": paid.sent_ref,
        "pay_to": (provider.pay_to or []) if pays else None,
        "phone": provider.phone if provider.phone_public else None,
        "gift": (
            {
                "id": gift.id,
                "status": lifecycle.status_now(gift.status, gift.pickup_end, now),
                "pickup_end": gift.pickup_end,
            }
            if gift
            else None
        ),
        "taken": _taken(paid, gift),
        "needs_dates": gift is not None or source is None or source.pickup_end <= now,
        "due_at": None if late else paid.due_at,
        "created_at": paid.created_at,
        "received_at": paid.received_at,
        "invoice": invoice,
    }


def _taken(paid: PaidForward, gift: Listing | None) -> int:
    return min(paid.quantity, paid.taken_before + (gift.qty_handed if gift else 0))


def view(db: Session, paid_id: uuid.UUID, user: User) -> dict[str, Any]:
    row = db.execute(
        _rows(PaidForward.id == paid_id).execution_options(populate_existing=True)
    ).first()
    if row is None:
        raise AppError("NOT_FOUND")
    sheets = invoices.refs(db, Invoice.paid_id, [paid_id])
    return _view(row, _side(db, row[0], user), sheets.get(paid_id))


def _side(db: Session, paid: PaidForward, user: User) -> str:
    if paid.payer_id == user.id:
        return "payer"
    if providers.role_in(db, paid.provider_id, user) is None:
        raise AppError("NOT_FOUND")  # not even that it exists
    return "shop"


def search(
    db: Session,
    user: User,
    side: str,
    provider_id: uuid.UUID | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    if side == "payer":
        conditions = [PaidForward.payer_id == user.id]
        if provider_id:
            conditions.append(PaidForward.provider_id == provider_id)
    else:
        if provider_id:
            providers.require_member(db, provider_id, user)
        own = [provider_id] if provider_id else providers.ids_of(db, user)
        conditions = [PaidForward.provider_id.in_(own), PaidForward.payer_id != user.id]
    before = decode_cursor(cursor, uuid.UUID)
    if before:
        conditions.append(PaidForward.id < before[0])
    rows = db.execute(_rows(*conditions).order_by(PaidForward.id.desc()).limit(limit + 1)).all()
    result = page(list(rows), limit, lambda row: encode_cursor(row[0].id))
    sheets = invoices.refs(db, Invoice.paid_id, [row[0].id for row in result["items"]])
    result["items"] = [_view(row, side, sheets.get(row[0].id)) for row in result["items"]]
    return result


# --- Asking -------------------------------------------------------------------
def _by_key(db: Session, user: User, key: uuid.UUID) -> uuid.UUID | None:
    return db.scalar(
        select(PaidForward.id).where(
            PaidForward.payer_id == user.id, PaidForward.idempotency_key == key
        )
    )


def ask(db: Session, user: User, data: PaidIn, key: uuid.UUID) -> dict[str, Any]:
    # One at a time per person, so that neither the key nor the limit can be raced.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:u, 2))"), {"u": str(user.id)})
    if done := _by_key(db, user, key):
        return view(db, done, user)
    now = clock.utcnow()
    offer = _offer(db, user, data, now) if data.listing_id else None
    provider_id = offer.provider_id if offer else data.provider_id
    assert provider_id
    provider = providers.get(db, provider_id)
    if provider.suspended_at:
        raise AppError("NOT_FOUND")
    if providers.role_in(db, provider.id, user) is not None:
        raise AppError("OWN_LISTING")
    if provider.id in blocks.hidden_from(db, user):
        raise AppError("BLOCKED")
    if provider.kind == INDIVIDUAL or provider.checked_at is None:
        # Whoever takes money for somebody else's bread must be known to be there.
        raise AppError("SHOP_NOT_VERIFIED")
    still_open = db.scalar(
        select(func.count()).where(
            PaidForward.payer_id == user.id,
            PaidForward.state.in_(_OPEN),
            or_(PaidForward.due_at.is_(None), PaidForward.due_at > now),
        )
    )
    if (still_open or 0) >= MAX_OPEN:
        raise AppError("PAID_LIMIT", max=MAX_OPEN)
    price = offer.price if offer else None
    paid = PaidForward(
        id=uuid7(),
        provider_id=provider.id,
        payer_id=user.id,
        idempotency_key=key,
        listing_id=offer.id if offer else None,
        title=offer.title if offer else data.title,
        category=offer.category if offer else data.category,
        quantity=data.quantity,
        unit_label=(offer.unit_label if offer else data.unit_label) or None,
        amount=price * data.quantity if price else None,
        note=data.note or None,
        # An offer says how much. Anything else the shop has to answer first.
        state="agreed" if price else "asked",
        taken_before=0,
        created_at=now,
        due_at=now + (TO_PAY if price else TO_ANSWER),
    )
    db.add(paid)
    _tell_shop(db, paid, user, paid.state)
    db.commit()
    return view(db, paid.id, user)


def _offer(db: Session, user: User, data: PaidIn, now: datetime) -> Listing:
    assert data.listing_id
    offer = listings.visible(db, data.listing_id, user)
    status = lifecycle.status_now(offer.status, offer.pickup_end, now)
    if status != "active":
        raise AppError("LISTING_CLOSED", status=status)
    if offer.price is None:
        raise invalid("listing_id", "this is free already")
    if data.quantity > offer.available:
        raise AppError("NOT_ENOUGH_LEFT", available=offer.available)
    return offer


# --- Steps --------------------------------------------------------------------
def _locked(db: Session, paid_id: uuid.UUID, user: User, side: str, *states: str) -> PaidForward:
    """The row, held until this transaction ends, when it is this person's turn."""
    paid = db.scalars(
        select(PaidForward)
        .where(PaidForward.id == paid_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if paid is None:
        raise AppError("NOT_FOUND")
    if _side(db, paid, user) != side:
        raise AppError("FORBIDDEN")
    now = clock.utcnow()
    if paid.due_at and paid.due_at <= now:
        _close(paid, "lapsed", paid.due_at)
        db.commit()
    if paid.state not in states:
        raise AppError("INVALID_STATE", state=paid.state)
    return paid


def _close(paid: PaidForward, reason: str, when: datetime) -> None:
    paid.state, paid.end_reason, paid.closed_at, paid.due_at = "closed", reason, when, None


def _about(paid: PaidForward, state: str, **more: Any) -> dict[str, Any]:
    return {"paid_id": paid.id, "title": paid.title, "state": state, **more}


def _tell_shop(db: Session, paid: PaidForward, payer: User, state: str) -> None:
    people = member_ids(db, paid.provider_id)
    notify(db, people, "paid_shop", **_about(paid, state, name=payer.shown_name))


def _tell_payer(db: Session, paid: PaidForward, state: str) -> None:
    shop = db.get_one(Provider, paid.provider_id)
    notify(db, [paid.payer_id], "paid_payer", **_about(paid, state, name=shop.name))


def price(db: Session, paid_id: uuid.UUID, user: User, amount: Any) -> dict[str, Any]:
    paid = _locked(db, paid_id, user, "shop", "asked")
    paid.amount, paid.state, paid.due_at = amount, "agreed", clock.utcnow() + TO_PAY
    _tell_payer(db, paid, "agreed")
    db.commit()
    return view(db, paid.id, user)


def sent(db: Session, paid_id: uuid.UUID, user: User, data: SentIn) -> dict[str, Any]:
    paid = _locked(db, paid_id, user, "payer", "agreed")
    # Money may be on its way, so from here on nothing ends by itself.
    paid.state, paid.due_at = "sent", None
    paid.sent_way, paid.sent_ref = data.way, data.reference or None
    _tell_shop(db, paid, user, "sent")
    db.commit()
    return view(db, paid.id, user)


def missing(db: Session, paid_id: uuid.UUID, user: User) -> dict[str, Any]:
    """The shop looked and there is nothing yet."""
    paid = _locked(db, paid_id, user, "shop", "sent")
    paid.state, paid.due_at = "agreed", clock.utcnow() + TO_PAY
    _tell_payer(db, paid, "missing")
    db.commit()
    return view(db, paid.id, user)


def close(db: Session, paid_id: uuid.UUID, user: User) -> dict[str, Any]:
    """Not this time. Once money was sent, only the shop can say so, and it means that the
    payer got it back for whatever nobody has taken."""
    found = db.get(PaidForward, paid_id)
    if found is None:
        raise AppError("NOT_FOUND")
    now = clock.utcnow()
    if _side(db, found, user) == "payer":
        paid = _locked(db, paid_id, user, "payer", "asked", "agreed")
        _close(paid, "cancelled", now)
        _tell_shop(db, paid, user, "cancelled")
    else:
        paid = _locked(db, paid_id, user, "shop", *_OPEN, "received")
        reason = "declined" if paid.state in ("asked", "agreed") else "returned"
        if paid.gift_id:
            gift = lifecycle.locked(db, paid.gift_id)
            lifecycle.expire_overdue(db, gift)
            if _taken(paid, gift) >= paid.quantity:
                raise AppError("INVALID_STATE", state=paid.state)
            lifecycle.withdraw(db, gift, user, cancel_claims=False)
        _close(paid, reason, now)
        invoices.void(db, "returned", paid_id=paid.id)
        _tell_payer(db, paid, reason)
    db.commit()
    return view(db, paid.id, user)


# --- The portions -------------------------------------------------------------
def received(db: Session, paid_id: uuid.UUID, user: User, data: GiftIn) -> dict[str, Any]:
    """The shop has the money, and the portions go up for whoever needs them."""
    paid = _locked(db, paid_id, user, "shop", "agreed", "sent")
    source = lifecycle.locked(db, paid.listing_id) if paid.listing_id else None
    if source and source.status in ("frozen", "hidden"):
        raise AppError("LISTING_CLOSED", status=source.status)
    _put_up(db, paid, user, data, source, paid.quantity)
    if source:
        # These are not for sale any more.
        source.qty_total -= min(paid.quantity, max(0, source.available))
        lifecycle.refresh_status(source)
    paid.state, paid.due_at = "received", None
    paid.received_at, paid.confirmed_by = clock.utcnow(), user.id
    invoices.for_paid(db, paid)
    _tell_payer(db, paid, "received")
    db.commit()
    return view(db, paid.id, user)


def again(db: Session, paid_id: uuid.UUID, user: User, data: GiftIn) -> dict[str, Any]:
    """The offer is over and not everything was taken: the rest goes up with new dates."""
    paid = _locked(db, paid_id, user, "shop", "received")
    assert paid.gift_id
    gift = lifecycle.locked(db, paid.gift_id)
    lifecycle.expire_overdue(db, gift)
    left = paid.quantity - _taken(paid, gift)
    over = gift.pickup_end <= clock.utcnow() and gift.status not in ("frozen", "hidden")
    if not over or left <= 0:
        raise AppError("INVALID_STATE", state=paid.state)
    if gift.qty_reserved:
        raise AppError("HAS_LIVE_CLAIMS", count=gift.qty_reserved)
    paid.taken_before = _taken(paid, gift)
    _put_up(db, paid, user, data, gift, left)
    paid.told_left = False
    db.commit()
    return view(db, paid.id, user)


_KEPT = ("description", "storage_note", "contains", "media_ids", "category")
_DATES = ("pickup_start", "pickup_end", "expiry_date", "expiry_class")


def _put_up(
    db: Session, paid: PaidForward, user: User, data: GiftIn, like: Listing | None, quantity: int
) -> None:
    now = clock.utcnow()
    provider = db.get_one(
        Provider, paid.provider_id, with_for_update={"key_share": True}, populate_existing=True
    )
    if provider.suspended_at:
        raise AppError("FORBIDDEN", "This business is suspended")
    values: dict[str, Any] = {"category": paid.category}
    if like:
        for name in (*_KEPT, "product_id", "feeds_people"):
            values[name] = getattr(like, name)
    values["unit_label"] = paid.unit_label
    values |= {name: value for name in _KEPT if (value := getattr(data, name)) is not None}
    if data.pickup_end:
        values |= {name: getattr(data, name) for name in _DATES}
        values["pickup_start"] = data.pickup_start or now
    elif like and like.pickup_end > now:
        values |= {name: getattr(like, name) for name in (*_DATES, "cooked_at")}
    else:
        raise invalid("pickup_end", "until when people can come")
    try:
        offer = ListingInput(
            provider_id=provider.id,
            offer_type="free",
            title=paid.title,
            quantity=quantity,
            **values,
        )
    except ValidationError as exc:
        first = exc.errors()[0]
        raise invalid(".".join(str(part) for part in first["loc"]), first["msg"]) from None
    # What was copied went through the same rules when it was written.
    changed = {"quantity", "pickup_start", "pickup_end", "expiry_date", "expiry_class"}
    listings.check(offer, "free", home=False, changed=changed, now=now)
    media.check_usable(db, user, offer.media_ids, already=like.media_ids if like else ())
    gift = listings.put_up(db, user, provider, offer, None, home=False, paid_forward=True)
    paid.gift_id, paid.category = gift.id, gift.category


# --- By itself ----------------------------------------------------------------
def lapsed(now: datetime) -> Any:
    """For the worker: nobody answered, or nobody paid."""
    return (
        update(PaidForward)
        .where(PaidForward.due_at <= now, PaidForward.state.in_(("asked", "agreed")))
        .values(state="closed", end_reason="lapsed", closed_at=PaidForward.due_at, due_at=None)
    )


def remind(db: Session) -> int:
    """Somebody paid for portions that nobody took in time. The shop still has them to give."""
    left = PaidForward.quantity - PaidForward.taken_before - Listing.qty_handed
    rows = db.execute(
        select(PaidForward, left.label("left"))
        .join(Listing, Listing.id == PaidForward.gift_id)
        .where(
            PaidForward.state == "received",
            ~PaidForward.told_left,
            Listing.pickup_end <= clock.utcnow(),
            Listing.status.not_in(("frozen", "hidden")),
            left > 0,
        )
        .order_by(PaidForward.id)
        .limit(100)
        .with_for_update(of=PaidForward, skip_locked=True)
    ).all()
    for paid, count in rows:
        paid.told_left = True
        people = member_ids(db, paid.provider_id)
        notify(db, people, "paid_shop", **_about(paid, "left", left=count))
    db.commit()
    return len(rows)


def leave(db: Session, user: User, owned: Sequence[uuid.UUID]) -> None:
    """Somebody deletes their account. What they only meant to pay ends here; a shop that was
    paid first gives the portions, or the money back."""
    gift = aliased(Listing)
    owes = db.scalar(
        select(func.count())
        .select_from(PaidForward)
        .outerjoin(gift, gift.id == PaidForward.gift_id)
        .where(
            PaidForward.provider_id.in_(owned),
            or_(
                PaidForward.state == "sent",
                (PaidForward.state == "received")
                & (PaidForward.taken_before + gift.qty_handed < PaidForward.quantity),
            ),
        )
    )
    if owes:
        raise AppError("PAID_PORTIONS", "Somebody paid for portions this shop has not given yet")
    waiting = db.scalars(
        select(PaidForward)
        .where(
            or_(PaidForward.payer_id == user.id, PaidForward.provider_id.in_(owned)),
            PaidForward.state.in_(("asked", "agreed")),
        )
        .order_by(PaidForward.id)
        .with_for_update()
    ).all()
    for paid in waiting:
        mine = paid.payer_id == user.id
        _close(paid, "cancelled" if mine else "declined", clock.utcnow())
        if mine:
            _tell_shop(db, paid, user, "cancelled")
        else:
            _tell_payer(db, paid, "declined")
