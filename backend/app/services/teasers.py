"""What a visitor sees before signing in (contract 18.2).

No price, no giver, no place and no quantity: that is what signing in is for. The answers
are the same for everybody, so a CDN gives most of them and this server keeps the rest for
a minute.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, literal, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError
from app.core.kept import Kept
from app.core.middleware import request_base
from app.core.text import without_long_numbers
from app.geo import GOVERNORATES
from app.models import Listing
from app.reference import CATEGORIES
from app.services import carriers, media, verification

MOST = 24
_COUNTED = 1000
_KEEP_SECONDS = 60
_CATEGORY_NAMES = {category.slug: category.name_ar for category in CATEGORIES}
_COLUMNS = (
    Listing.id,
    Listing.offer_type,
    Listing.title,
    Listing.category,
    Listing.media_ids,
    Listing.governorate,
    Listing.discount_percent,
    Listing.expiry_date,
    Listing.expiry_class,
    Listing.pickup_end,
    Listing.delivery,
    Listing.price,
    Listing.cooked_at,
    Listing.paid_forward,
    Listing.carriers,
)

_lists: Kept[dict[str, Any]] = Kept(_KEEP_SECONDS, 1000)
_maps: Kept[dict[str, Any]] = Kept(_KEEP_SECONDS, 1)


def forget() -> None:
    """For tests: count anew."""
    _lists.clear()
    _maps.clear()


def _live() -> list[Any]:
    now = clock.utcnow()
    return [
        Listing.status == "active",
        Listing.pickup_end > now,
        verification.offer_is_in_time(now),
    ]


def offers(
    db: Session, governorate: str | None, category: str | None, offer_type: str | None, limit: int
) -> dict[str, Any]:
    # The addresses of pictures depend on how this server was called.
    key = (request_base.get(), governorate, category, offer_type)
    found = _lists.get(key)
    if found is None:
        with _lists.loading(key):
            found = _lists.get(key)
            if found is None:
                found = _offers(db, governorate, category, offer_type)
                _lists.put(key, found)
    return {**found, "items": found["items"][:limit]}


def _offers(
    db: Session, governorate: str | None, category: str | None, offer_type: str | None
) -> dict[str, Any]:
    wanted = _live()
    for column, value in (
        (Listing.governorate, governorate),
        (Listing.category, category),
        (Listing.offer_type, offer_type),
    ):
        if value:
            wanted.append(column == value)
    rows = db.execute(
        select(*_COLUMNS).where(*wanted).order_by(Listing.pickup_end, Listing.id).limit(MOST)
    ).all()
    total = len(rows)
    if total == MOST:
        some = select(literal(1)).where(*wanted).limit(_COUNTED + 1).subquery()
        total = db.scalar(select(func.count()).select_from(some)) or 0
    return {
        "items": _describe(db, rows),
        "total": min(total, _COUNTED),
        "capped": total > _COUNTED,
    }


def offer(db: Session, listing_id: uuid.UUID) -> dict[str, Any]:
    row = db.execute(select(*_COLUMNS).where(Listing.id == listing_id, *_live())).first()
    if row is None:
        raise AppError("NOT_FOUND")
    return _describe(db, [row])[0]


def _describe(db: Session, rows: Any) -> list[dict[str, Any]]:
    images = media.by_id(db, (row.media_ids[0] for row in rows if row.media_ids))
    shipped = carriers.for_offers(db, rows)
    return [
        {
            "id": row.id,
            "offer_type": row.offer_type,
            "title": without_long_numbers(row.title) or _CATEGORY_NAMES[row.category],
            "category": row.category,
            "image": images.get(row.media_ids[0]) if row.media_ids else None,
            "governorate": row.governorate,
            "area": _area(row.governorate),
            "discount_percent": row.discount_percent,
            "expiry_date": row.expiry_date,
            "expiry_class": row.expiry_class,
            "pickup_end": row.pickup_end,
            "delivers": row.delivery is not None,
            "ships": bool(shipped.get(row.id)),
        }
        for row in rows
    ]


def _area(governorate: str) -> dict[str, str]:
    """No quarter, not even for a shop: on the map of shops it would tell which one."""
    place = GOVERNORATES[governorate]
    return {"name_ar": place.name_ar, "name_en": place.name_en}


def by_governorate(db: Session) -> dict[str, Any]:
    found = _maps.get("all")
    if found is None:
        with _maps.loading("all"):
            found = _maps.get("all")
            if found is None:
                found = _by_governorate(db)
                _maps.put("all", found)
    return found


def _by_governorate(db: Session) -> dict[str, Any]:
    free = func.count().filter(Listing.offer_type == "free")
    rows = db.execute(
        select(Listing.governorate, func.count().label("offers"), free.label("free"))
        .where(*_live())
        .group_by(Listing.governorate)
    )
    counts = {row.governorate: (row.offers, row.free) for row in rows}
    items = []
    for code in GOVERNORATES:
        offers_there, free_there = counts.get(code, (0, 0))
        items.append({"governorate": code, "offers": offers_there, "free": free_there})
    return {"items": items, "total": sum(offers for offers, _ in counts.values())}
