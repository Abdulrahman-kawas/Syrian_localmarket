"""How a listing looks to somebody. The only code that turns rows into ``Card``s.

A household's exact point stays in ``lat``/``lng``; everything below uses the public one.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import bindparam, select
from sqlalchemy.orm import Session

from app.core import clock
from app.geo import distance_km, shown_distance
from app.models import Listing, Provider
from app.reference import INDIVIDUAL
from app.services import carriers, media
from app.services.lifecycle import status_now

# Exactly what a card needs; the feed selects these and nothing else.
CARD_COLUMNS = (
    Listing.id,
    Listing.offer_type,
    Listing.status,
    Listing.title,
    Listing.category,
    Listing.product_id,
    Listing.media_ids,
    Listing.provider_id,
    Listing.provider_name,
    Listing.provider_kind,
    Listing.area_ar,
    Listing.area_en,
    Listing.governorate,
    Listing.price,
    Listing.original_price,
    Listing.discount_percent,
    Listing.unit_label,
    Listing.qty_total,
    Listing.qty_reserved,
    Listing.qty_handed,
    Listing.feeds_people,
    Listing.expiry_date,
    Listing.expiry_class,
    Listing.pickup_start,
    Listing.pickup_end,
    Listing.public_lat,
    Listing.public_lng,
    Listing.created_at,
    Listing.delivery,
    Listing.pickup_place,
    Listing.address,
    Listing.paid_forward,
    Listing.cooked_at,
    Listing.carriers,
)


@dataclass(frozen=True)
class Viewpoint:
    """Where the person is, when they told us."""

    lat: float
    lng: float
    radius_km: float | None = None


def card(
    row: Any,
    images: dict[uuid.UUID, dict[str, Any]],
    giver: Any,
    viewpoint: Viewpoint | None = None,
    *,
    ships: bool,
) -> dict[str, Any]:
    """``giver`` is the provider, or a row with ``checked_at`` and ``deals_count``."""
    exact = row.provider_kind != INDIVIDUAL and row.pickup_place != "third"
    distance: int | None = None
    within: bool | None = None
    if viewpoint:
        km = distance_km(viewpoint.lat, viewpoint.lng, row.public_lat, row.public_lng)
        distance = shown_distance(km * 1000, exact=exact)
        within = km <= viewpoint.radius_km if viewpoint.radius_km is not None else None
    return {
        "id": row.id,
        "offer_type": row.offer_type,
        "status": status_now(row.status, row.pickup_end, clock.utcnow()),
        "title": row.title,
        "category": row.category,
        "product_id": row.product_id,
        "image": images.get(row.media_ids[0]) if row.media_ids else None,
        "provider": {
            "id": row.provider_id,
            "name": row.provider_name,
            "kind": row.provider_kind,
            "verified": giver.checked_at is not None,
            "deals": giver.deals_count,
        },
        "area": {"name_ar": row.area_ar, "name_en": row.area_en},
        "street": (row.address or {}).get("street") if exact else None,
        "governorate": row.governorate,
        "price": row.price,
        "original_price": row.original_price,
        "discount_percent": row.discount_percent,
        "currency": "SYP",
        "unit_label": row.unit_label,
        "quantity_available": row.qty_total - row.qty_reserved - row.qty_handed,
        "quantity_total": row.qty_total,
        "feeds_people": row.feeds_people,
        "expiry_date": row.expiry_date,
        "expiry_class": row.expiry_class,
        "pickup_start": row.pickup_start,
        "pickup_end": row.pickup_end,
        "distance_m": distance,
        "location_exact": exact,
        "within_radius": within,
        "delivers": row.delivery is not None,
        "ships": ships,
        "paid_forward": row.paid_forward,
    }


_GIVERS = select(Provider.id, Provider.checked_at, Provider.deals_count).where(
    Provider.id.in_(bindparam("ids", expanding=True))
)


def _givers(db: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, Any]:
    """What a card says about trust: one read for a whole page, by primary key."""
    return {row.id: row for row in db.execute(_GIVERS, {"ids": list(ids)})}


def cards(
    db: Session, rows: Sequence[Any], viewpoint: Viewpoint | None = None
) -> list[dict[str, Any]]:
    if not rows:
        return []
    images = media.by_id(db, (row.media_ids[0] for row in rows if row.media_ids))
    givers = _givers(db, {row.provider_id for row in rows})
    shipped = carriers.for_offers(db, rows)
    return [
        card(row, images, givers[row.provider_id], viewpoint, ships=bool(shipped.get(row.id)))
        for row in rows
    ]
