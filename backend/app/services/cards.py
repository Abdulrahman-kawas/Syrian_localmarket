"""How a listing looks to somebody. The only code that turns rows into ``Card``s.

A household's exact point stays in ``lat``/``lng``; everything below uses the public one.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core import clock
from app.geo import distance_km, shown_distance
from app.models import Listing
from app.reference import INDIVIDUAL
from app.services import media
from app.services.lifecycle import status_now

# Exactly what a card needs; the feed selects these and nothing else.
CARD_COLUMNS = (
    Listing.id,
    Listing.offer_type,
    Listing.status,
    Listing.title,
    Listing.category,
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
)


@dataclass(frozen=True)
class Viewpoint:
    """Where the person is, when they told us."""

    lat: float
    lng: float
    radius_km: float | None = None


def card(
    row: Any, images: dict[uuid.UUID, dict[str, Any]], viewpoint: Viewpoint | None = None
) -> dict[str, Any]:
    exact = row.provider_kind != INDIVIDUAL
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
        "image": images.get(row.media_ids[0]) if row.media_ids else None,
        "provider": provider_ref(row),
        "area": {"name_ar": row.area_ar, "name_en": row.area_en},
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
    }


def provider_ref(row: Any) -> dict[str, Any]:
    return {"id": row.provider_id, "name": row.provider_name, "kind": row.provider_kind}


def cards(
    db: Session, rows: Sequence[Any], viewpoint: Viewpoint | None = None
) -> list[dict[str, Any]]:
    images = media.by_id(db, (row.media_ids[0] for row in rows if row.media_ids))
    return [card(row, images, viewpoint) for row in rows]
