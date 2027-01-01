"""Posting, reading and changing offers (docs/CONTRACT.md section 6)."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta
from decimal import ROUND_FLOOR, Decimal
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, invalid
from app.core.ids import uuid7
from app.core.pages import decode_cursor, encode_cursor, page
from app.core.text import normalize_landline, normalize_phone
from app.geo import home_public_point, search_point, tile_of
from app.models import Claim, Listing, Provider, User, Wait
from app.reference import INDIVIDUAL, LIVE_STATES
from app.schemas.catalog import ListingFields, ListingInput
from app.schemas.common import DeliveryOffer
from app.services import (
    alerts,
    cards,
    carriers,
    claims,
    custody,
    lifecycle,
    media,
    products,
    providers,
    trust,
    verification,
    waits,
)

MIN_DISCOUNT_PERCENT = 10
MAX_IMAGES = 5
_DAY = timedelta(hours=24)
# Section 15.0: the giver decides from which day to which day.
_START_AHEAD, _END_AHEAD = timedelta(days=14), timedelta(days=30)
_COOKED_KEEPS = timedelta(hours=48)
_CLOCK_SLACK = timedelta(minutes=2)
_LIVE_LIMIT_NEW_HOME, _LIVE_LIMIT_HOME, _LIVE_LIMIT_BUSINESS = 2, 5, 500
_MAX_QUANTITY = {
    ("free", True): 10,
    ("free", False): 500,
    ("sale", True): 20,
    ("sale", False): 60_000,
}
# With open claims only these may change; people already planned around the rest.
_ALWAYS_EDITABLE = {"description", "storage_note", "media_ids", "carriers"}


def geography(listing_id: uuid.UUID, lat: float, lng: float) -> str:
    near_lat, near_lng = search_point(listing_id, lat, lng)
    return f"SRID=4326;POINT({near_lng:.9f} {near_lat:.9f})"


# --- Rules --------------------------------------------------------------------
def check(
    data: ListingFields, offer_type: str, *, home: bool, changed: set[str], now: datetime
) -> None:
    """Section 6, table of rules. In an edit, only rules about changed fields run."""
    if changed & {"price", "original_price"}:
        _check_price(data, offer_type)
    if "quantity" in changed and data.quantity > _MAX_QUANTITY[(offer_type, home)]:
        raise invalid("quantity", f"at most {_MAX_QUANTITY[(offer_type, home)]}")
    if offer_type == "free" and data.max_per_person is not None:
        raise invalid("max_per_person", "a free portion is always one per person")
    if offer_type == "sale" and data.hold_minutes is not None:
        raise invalid("hold_minutes", "only free offers have a hold time")
    if changed & {"pickup_start", "pickup_end", "cooked_at"}:
        _check_window(data, now=now)
    if changed & {"pickup_end", "expiry_date", "expiry_class"}:
        _check_expiry(data)
    if changed & {"cooked_at", "category"}:
        _check_cooked(data, home=home, now=now)
    third = data.pickup_place == "third"
    if third != (data.keeper is not None):
        raise invalid("keeper", "who keeps it, together with pickup_place third")
    if home or third:
        for field in ("lat", "lng", "address_note"):
            if not getattr(data, field) and getattr(data, field) != 0:
                raise invalid(field, "needed so that people can find it")
        if data.auto_accept and data.pickup_place == "door":
            raise invalid("auto_accept", "only possible at a landmark")


def _check_price(data: ListingFields, offer_type: str) -> None:
    if offer_type == "free":
        for field in ("price", "original_price"):
            if getattr(data, field) is not None:
                raise invalid(field, "a free offer has no price")
        return
    for field in ("price", "original_price"):
        if not getattr(data, field):
            raise invalid(field, "must be above zero")
    assert data.price is not None and data.original_price is not None
    if data.price * 100 > data.original_price * (100 - MIN_DISCOUNT_PERCENT):
        raise AppError("DISCOUNT_TOO_SMALL", min_percent=MIN_DISCOUNT_PERCENT)


def _discount(price: Decimal | None, original: Decimal | None) -> int | None:
    if price is None or not original:
        return None
    return int(((original - price) * 100 / original).to_integral_value(ROUND_FLOOR))


def _check_window(data: ListingFields, *, now: datetime) -> None:
    if data.pickup_end <= now:
        raise invalid("pickup_end", "already over")
    if data.pickup_end <= data.pickup_start:
        raise invalid("pickup_end", "must be after pickup_start")
    if data.pickup_start > now + _START_AHEAD:
        raise invalid("pickup_start", f"at most {_START_AHEAD.days} days from now")
    if data.pickup_end > now + _END_AHEAD:
        raise invalid("pickup_end", f"at most {_END_AHEAD.days} days from now")
    if data.cooked_at and data.pickup_end > data.cooked_at + _COOKED_KEEPS:
        raise invalid("pickup_end", "at most 48 hours after cooked_at")


def _check_expiry(data: ListingFields) -> None:
    if (data.expiry_date is None) != (data.expiry_class is None):
        field = "expiry_class" if data.expiry_class is None else "expiry_date"
        raise invalid(field, "send expiry_date and expiry_class together")
    if data.expiry_date and (
        data.expiry_date < clock.today() or data.pickup_end > clock.end_of_day(data.expiry_date)
    ):
        raise AppError("PAST_USE_BY")


def _check_cooked(data: ListingFields, *, home: bool, now: datetime) -> None:
    if data.cooked_at is None:
        if home and data.category == "cooked":
            raise invalid("cooked_at", "needed for cooked food from a home")
        return
    if data.cooked_at < now - _DAY:
        raise invalid("cooked_at", "more than 24 hours ago")
    if data.cooked_at > now + _CLOCK_SLACK:
        raise invalid("cooked_at", "in the future")


def _check_room(db: Session, provider: Provider, now: datetime) -> None:
    if provider.kind != INDIVIDUAL:
        limit = _LIVE_LIMIT_BUSINESS
    else:
        limit = _LIVE_LIMIT_HOME if provider.handovers_count else _LIVE_LIMIT_NEW_HOME
    live = db.scalar(
        select(func.count()).where(
            Listing.provider_id == provider.id,
            Listing.status.in_(("active", "reserved", "paused")),
            Listing.pickup_end > now,
        )
    )
    if (live or 0) >= limit:
        raise AppError("LISTING_LIMIT", max=limit)


# --- Posting ------------------------------------------------------------------
def _by_key(db: Session, user: User, key: uuid.UUID) -> Listing | None:
    return db.scalars(
        select(Listing).where(Listing.created_by == user.id, Listing.idempotency_key == key)
    ).first()


def create(db: Session, user: User, data: ListingInput, key: uuid.UUID) -> dict[str, Any]:
    done = _by_key(db, user, key)
    if done:
        return detail(db, done, user)
    now = clock.utcnow()
    chosen = _chosen_provider(db, user, data.provider_id)
    home = chosen is None
    check(data, data.offer_type, home=home, changed=set(ListingFields.model_fields), now=now)
    if chosen is None:
        assert data.lat is not None and data.lng is not None
        provider = providers.household(db, user, data.lat, data.lng)
    else:
        provider = db.get_one(
            Provider, chosen, with_for_update={"key_share": True}, populate_existing=True
        )
    if provider.suspended_at:
        raise AppError("FORBIDDEN", "This business is suspended")
    verification.require_time_left(db, provider)
    _check_room(db, provider, now)
    media.check_usable(db, user, data.media_ids)
    products.check_choice(db, data.product_id)
    try:
        listing = put_up(db, user, provider, data, key, home=home)
    except IntegrityError:
        # The same request twice at once: the other one won.
        db.rollback()
        done = _by_key(db, user, key)
        if done is None:
            raise
        return detail(db, done, user)
    db.commit()
    return detail(db, listing, user)


def put_up(
    db: Session,
    user: User,
    provider: Provider,
    data: ListingInput,
    key: uuid.UUID | None,
    *,
    home: bool,
    paid_forward: bool = False,
) -> Listing:
    """Write a checked offer and its first record. The caller commits."""
    listing = Listing(
        provider_id=provider.id,
        created_by=user.id,
        idempotency_key=key,
        provider_name=user.alias if home else provider.name,
        provider_kind=provider.kind,
        provider_checked=provider.checked_at is not None,
        offer_type=data.offer_type,
        status="active",
        qty_reserved=0,
        qty_handed=0,
        silent_count=0,
        governorate=provider.governorate,
        area_ar=provider.area_ar,
        area_en=provider.area_en,
        created_at=clock.utcnow(),
        paid_forward=paid_forward,
    )
    listing.id = uuid7()
    listing.product_chosen = data.product_id is not None
    _apply(listing, data, home=home)
    _place(listing, provider)
    carriers.check_choice(db, listing)
    db.add(listing)
    db.flush()
    detail: dict[str, Any] = {
        "title": listing.title,
        "offer_type": listing.offer_type,
        "quantity": listing.qty_total,
    }
    if paid_forward:
        detail["paid_forward"] = True
    custody.record(db, listing, "published", actor=user, giver=user if home else None, **detail)
    alerts.put_up(db, listing)
    return listing


def _chosen_provider(db: Session, user: User, provider_id: uuid.UUID | None) -> uuid.UUID | None:
    """None means the caller's own household, also when they name it by id."""
    if provider_id is None:
        return None
    provider = providers.get(db, provider_id)
    providers.require_member(db, provider_id, user)
    return None if provider.kind == INDIVIDUAL else provider.id


def _apply(listing: Listing, data: ListingFields, *, home: bool) -> None:
    for field in (
        "title",
        "category",
        "product_id",
        "cooked_at",
        "price",
        "original_price",
        "feeds_people",
        "max_per_person",
        "expiry_date",
        "expiry_class",
        "pickup_start",
        "pickup_end",
    ):
        setattr(listing, field, getattr(data, field))
    for field in ("description", "storage_note", "unit_label"):
        setattr(listing, field, getattr(data, field) or None)
    listing.contains = list(dict.fromkeys(data.contains))
    listing.media_ids = list(dict.fromkeys(data.media_ids))
    listing.carriers = list(dict.fromkeys(data.carriers))
    listing.discount_percent = _discount(data.price, data.original_price)
    listing.qty_total = data.quantity
    listing.delivery = data.delivery.model_dump(mode="json") if data.delivery else None
    if listing.offer_type == "free":
        listing.hold_minutes = data.hold_minutes or lifecycle.FREE_HOLD_MINUTES
    listing.contact_phone = _phone("contact_phone", data.contact_phone)
    listing.keeper = _keeper(data, listing.keeper)
    if home or data.keeper:
        assert data.lat is not None and data.lng is not None
        listing.lat, listing.lng = data.lat, data.lng
        listing.address = data.address.model_dump() if data.address else None
        listing.address_note = data.address_note
        listing.pickup_place = data.pickup_place or "landmark"
    else:
        listing.pickup_place = "premises"
    listing.auto_accept = data.auto_accept if home else True


def _phone(field: str, raw: str | None) -> str | None:
    if not raw:
        return None
    phone = normalize_phone(raw) or normalize_landline(raw)
    if phone is None:
        raise invalid(field, "not a phone number")
    return phone


def _keeper(data: ListingFields, before: dict[str, Any] | None) -> dict[str, str | None] | None:
    """Somebody else gets a page of their own, and the one before loses theirs."""
    if data.keeper is None:
        return None
    who = {"name": data.keeper.name, "phone": _phone("keeper.phone", data.keeper.phone)}
    if before and {**before, **who} == before:
        return before
    return {**who, "code": secrets.token_urlsafe(18)}


def _place(listing: Listing, provider: Provider) -> None:
    listing.governorate = provider.governorate
    listing.area_ar, listing.area_en = provider.area_ar, provider.area_en
    if listing.private_place:
        listing.public_lat, listing.public_lng = home_public_point(listing.lat, listing.lng)
        if provider.kind != INDIVIDUAL:
            where = providers.place_of(listing.lat, listing.lng, private=True)
            listing.governorate, listing.area_ar, listing.area_en = where
    else:
        listing.lat = listing.public_lat = provider.lat
        listing.lng = listing.public_lng = provider.lng
        listing.address, listing.address_note = provider.address, provider.address_note
    listing.geo = geography(listing.id, listing.public_lat, listing.public_lng)  # type: ignore[assignment]
    listing.tile_x, listing.tile_y = tile_of(listing.public_lat, listing.public_lng)


# --- Reading ------------------------------------------------------------------
def visible(db: Session, listing_id: uuid.UUID, viewer: User) -> Listing:
    """The listing, or NOT_FOUND when it was taken away and is none of their business."""
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise AppError("NOT_FOUND")
    if listing.status not in ("hidden", "withdrawn"):
        return listing
    involved = (
        viewer.role == "admin"
        or providers.role_in(db, listing.provider_id, viewer) is not None
        or db.scalar(
            select(Claim.id)
            .where(Claim.listing_id == listing.id, Claim.claimant_id == viewer.id)
            .limit(1)
        )
        is not None
    )
    if not involved:
        raise AppError("NOT_FOUND")
    return listing


def detail(
    db: Session,
    listing: Listing,
    viewer: User,
    viewpoint: cards.Viewpoint | None = None,
) -> dict[str, Any]:
    images = media.by_id(db, listing.media_ids)
    hidden = listing.private_place
    provider = db.get_one(Provider, listing.provider_id)
    mine = providers.role_in(db, listing.provider_id, viewer) is not None
    newest = db.execute(
        select(Claim.id, Claim.state)
        .where(Claim.listing_id == listing.id, Claim.claimant_id == viewer.id)
        .order_by(Claim.id.desc())
        .limit(1)
    ).first()
    block = claims.obstacle(db, viewer, listing, quantity=1)
    companies = carriers.for_offers(db, [listing]).get(listing.id, [])
    return {
        **cards.card(listing, images, provider, viewpoint, ships=bool(companies)),
        "description": listing.description,
        "storage_note": listing.storage_note,
        "contains": listing.contains,
        "cooked_at": listing.cooked_at,
        "images": [images[i] for i in listing.media_ids if i in images],
        "location": {"lat": listing.public_lat, "lng": listing.public_lng, "exact": not hidden},
        "pickup_place": listing.pickup_place,
        "keeper": (
            {
                "name": listing.keeper["name"],
                "phone": listing.keeper["phone"],
                "link": f"{listing.id}.{listing.keeper['code']}",
            }
            if listing.keeper and mine
            else None
        ),
        "contact_phone": listing.contact_phone if mine else None,
        "address": None if hidden else listing.address,
        "address_note": None if hidden else listing.address_note,
        "phone": (
            provider.phone if provider.phone_public and provider.kind != INDIVIDUAL else None
        ),
        "delivery": listing.delivery,
        "carriers": [carriers.view(company) for company in companies],
        "carrier_ids": listing.carriers if mine else None,
        "hold_minutes": listing.hold_minutes,
        "max_per_person": listing.max_per_person,
        "created_at": listing.created_at,
        "trust": trust.of_provider(provider, db.get_one(User, provider.owner_id)),
        "is_mine": mine,
        "auto_accept": listing.auto_accept,
        "my_claim": {"id": newest.id, "state": newest.state} if newest else None,
        "claim_block": {"code": block.code, "until": claims.until(block)} if block else None,
        "line": waits.line(db, listing, viewer, block),
    }


_LIVE_CLAIMS = (
    select(func.count())
    .where(Claim.listing_id == Listing.id, Claim.state.in_(LIVE_STATES))
    .correlate(Listing)
    .scalar_subquery()
    .label("live_claims")
)
_WAITING = (
    select(func.count())
    .where(Wait.listing_id == Listing.id)
    .correlate(Listing)
    .scalar_subquery()
    .label("waiting")
)


def owner_cards(db: Session, rows: list[Any]) -> list[dict[str, Any]]:
    """Cards with stock details, for the giver and for administrators."""
    return [
        {
            **card,
            "quantity_reserved": row.qty_reserved,
            "quantity_handed": row.qty_handed,
            "live_claims": row.live_claims,
            "waiting": row.waiting,
        }
        for card, row in zip(cards.cards(db, rows), rows, strict=True)
    ]


def owner_rows(*conditions: Any) -> Any:
    return select(*cards.CARD_COLUMNS, _LIVE_CLAIMS, _WAITING).where(*conditions)


def mine(
    db: Session,
    user: User,
    state: str,
    provider_id: uuid.UUID | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    if provider_id:
        providers.require_member(db, provider_id, user)
    own = [provider_id] if provider_id else providers.ids_of(db, user)
    now = clock.utcnow()
    is_live = or_(
        Listing.status.not_in(("withdrawn", "expired")) & (Listing.pickup_end > now),
        _LIVE_CLAIMS.element > 0,
    )
    conditions = [Listing.provider_id.in_(own), is_live if state == "live" else ~is_live]
    after = decode_cursor(cursor, uuid.UUID)
    if after:
        conditions.append(Listing.id < after[0])
    rows = db.execute(owner_rows(*conditions).order_by(Listing.id.desc()).limit(limit + 1)).all()
    result = page(list(rows), limit, lambda row: encode_cursor(row.id))
    result["items"] = owner_cards(db, result["items"])
    return result


# --- Changing -----------------------------------------------------------------
def _editable(db: Session, listing_id: uuid.UUID, user: User) -> Listing:
    listing = lifecycle.locked(db, listing_id)
    providers.require_member(db, listing.provider_id, user)
    if listing.status == "withdrawn":
        raise AppError("NOT_FOUND")
    if listing.fact_written:  # it ended and is part of the market's figures
        raise AppError("LISTING_CLOSED", status="expired")
    lifecycle.expire_overdue(db, listing)
    return listing


def _current(listing: Listing) -> dict[str, Any]:
    home = listing.provider_kind == INDIVIDUAL
    values = {
        name: getattr(listing, name)
        for name in ListingFields.model_fields
        if name not in ("quantity", "pickup_place", "auto_accept", "delivery", "keeper")
    }
    return {
        **values,
        "quantity": listing.qty_total,
        "pickup_place": listing.pickup_place if listing.private_place else None,
        "keeper": (
            {name: listing.keeper[name] for name in ("name", "phone")} if listing.keeper else None
        ),
        "auto_accept": listing.auto_accept if home else False,
        "delivery": (
            DeliveryOffer.model_validate(listing.delivery).model_dump()
            if listing.delivery
            else None
        ),
    }


def edit(db: Session, listing_id: uuid.UUID, user: User, patch: Any) -> dict[str, Any]:
    listing = _editable(db, listing_id, user)
    home = listing.provider_kind == INDIVIDUAL
    before = _current(listing)
    given = {name: getattr(patch, name) for name in patch.model_fields_set if name != "status"}
    if "pickup_place" in given and given["pickup_place"] != "third":
        given["keeper"] = None
    if not home and given.get("pickup_place", before["pickup_place"]) != "third":
        # Otherwise a business offer is at the business, whatever the form sent.
        for field in ("lat", "lng", "address", "address_note", "auto_accept"):
            given.pop(field, None)
        if "pickup_place" in given:
            given["pickup_place"] = None
    elif "address" not in given and given.get("address_note", before["address_note"]) != (
        before["address_note"]
    ):
        given["address"] = None  # an older client typed a new line: the parts are out of date
    try:
        data = ListingFields.model_validate({**before, **given})
    except ValidationError as exc:
        first = exc.errors()[0]
        raise invalid(".".join(str(part) for part in first["loc"]), first["msg"]) from None
    after = data.model_dump()
    changed = {name for name in given if after[name] != before[name]}
    if listing.paid_forward and changed - _ALWAYS_EDITABLE:
        raise AppError("PAID_PORTIONS", "Somebody paid for these portions")
    _refuse_if_promised(db, listing, changed, data)
    check(data, listing.offer_type, home=home, changed=changed, now=clock.utcnow())
    if data.quantity < listing.qty_reserved + listing.qty_handed:
        raise invalid("quantity", "less than what is already promised or handed over")
    if (
        data.quantity > before["quantity"]
        or data.pickup_end > before["pickup_end"]
        or patch.status == "active"
    ):
        verification.require_time_left(db, db.get_one(Provider, listing.provider_id))
    if "product_id" in changed:
        products.check_choice(db, data.product_id)
        listing.product_chosen = data.product_id is not None
    if "media_ids" in changed:
        media.check_usable(db, user, data.media_ids, already=listing.media_ids)
    if changed:
        _apply(listing, data, home=home)
    if changed & {"title", "category"}:
        products.renamed(db, listing)
    if changed & {"lat", "lng", "pickup_place"}:
        if home:
            assert data.lat is not None and data.lng is not None
            _place(listing, providers.household(db, user, data.lat, data.lng))
        else:
            _place(listing, db.get_one(Provider, listing.provider_id))
    if "carriers" in changed:
        carriers.check_choice(db, listing, before["carriers"])
    _switch(listing, patch.status)
    lifecycle.next_in_line(db, listing)
    db.commit()
    return detail(db, listing, user)


def _refuse_if_promised(
    db: Session, listing: Listing, changed: set[str], data: ListingFields
) -> None:
    frozen = changed - _ALWAYS_EDITABLE
    if data.pickup_end > listing.pickup_end:
        frozen.discard("pickup_end")
    if frozen:
        live = len(lifecycle.live_claims(db, listing.id))
        if live:
            raise AppError("HAS_LIVE_CLAIMS", count=live)


def _switch(listing: Listing, status: str | None) -> None:
    if status and listing.status in ("frozen", "hidden"):
        raise AppError("LISTING_CLOSED", status=listing.status)
    if status == "paused":
        listing.status = "paused"
    elif status == "active":
        listing.silent_count = 0
        lifecycle.resume(listing)
    else:
        lifecycle.refresh_status(listing)


def set_stock(db: Session, listing_id: uuid.UUID, user: User, available: int) -> dict[str, Any]:
    listing = _editable(db, listing_id, user)
    if listing.paid_forward:
        raise AppError("PAID_PORTIONS", "Somebody paid for these portions")
    total = available + listing.qty_reserved + listing.qty_handed
    if total > listing.qty_total:
        verification.require_time_left(db, db.get_one(Provider, listing.provider_id))
    home = listing.provider_kind == INDIVIDUAL
    limit = _MAX_QUANTITY[(listing.offer_type, home)]
    if total > max(limit, listing.qty_total):
        raise invalid("quantity_available", f"at most {limit} in total")
    listing.qty_total = total
    lifecycle.refresh_status(listing)
    lifecycle.next_in_line(db, listing)
    db.commit()
    return detail(db, listing, user)


def withdraw(db: Session, listing_id: uuid.UUID, user: User, *, cancel_claims: bool) -> None:
    listing = lifecycle.locked(db, listing_id)
    providers.require_member(db, listing.provider_id, user)
    if listing.paid_forward and listing.qty_handed < listing.qty_total:
        # The shop either gives them, or gives the money back (contract, section 23).
        raise AppError("PAID_PORTIONS", "Somebody paid for these portions")
    lifecycle.withdraw(db, listing, user, cancel_claims=cancel_claims)
    db.commit()


def report(
    db: Session, listing_id: uuid.UUID, user: User, kind: str, note: str | None
) -> dict[str, Any]:
    visible(db, listing_id, user)
    listing = lifecycle.locked(db, listing_id)
    if kind == "fake_business" and listing.provider_kind == INDIVIDUAL:
        raise invalid("kind", "this is a home, not a business")
    owner_id = db.get_one(Provider, listing.provider_id).owner_id
    made = lifecycle.open_report(
        db, kind, listing=listing, reporter=user, against_id=owner_id, note=note
    )
    custody.record(db, listing, "reported", actor=user, kind=kind, report_id=str(made.id))
    db.commit()
    return {"id": made.id}
