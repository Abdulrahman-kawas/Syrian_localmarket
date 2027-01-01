"""Every business stands on the map, also without an offer today (contract 19.2).

Homes are not even in the index these queries use. No answer holds a phone number, an
owner or a figure; whether a shop has something today is said to signed-in people only.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import ColumnElement, Double, func, literal_column, select, text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.address import street_key
from app.core.errors import invalid
from app.geo import distance_km
from app.models import GeoStreet, Listing, Provider, User
from app.services import blocks, verification
from app.services.feed import matches
from app.services.map import Box

MAX_SHOPS = 300
# Clients round the corners of their view outwards.
MAX_SIDE = 0.1 + 0.0005
ON_STREET_KM = 1.5
NEAR_KM = 0.04
MAX_NEAR = 5
_KM_PER_DEGREE = 111.32

# Word for word as in the index ``ix_providers_spot``, or it would not be used.
SPOT: ColumnElement[Any] = literal_column(
    "ST_SetSRID(ST_MakePoint(providers.lng, providers.lat), 4326)"
)
_OPEN = text("providers.kind <> 'individual' AND providers.suspended_at IS NULL")


def in_box(box: Box) -> ColumnElement[bool]:
    frame = func.ST_MakeEnvelope(box.west, box.south, box.east, box.north, 4326)
    inside: ColumnElement[bool] = SPOT.op("&&", is_comparison=True)(frame)
    return inside


def around(lat: float, lng: float, km: float) -> Box:
    north = km / _KM_PER_DEGREE
    east = north / max(math.cos(math.radians(lat)), 0.1)
    return Box(lng - east, lat - north, lng + east, lat + north)


def _nearest_first(lat: float, lng: float, named: bool = False) -> ColumnElement[Any]:
    here = func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326)
    if named:
        # Few have the name. Walking outwards through all the others would take longer than
        # finding those few and putting them in order.
        return func.ST_Distance(SPOT, here, type_=Double)
    order: ColumnElement[Any] = SPOT.op("<->", return_type=Double)(here)
    return order


# --- The view -----------------------------------------------------------------
def on_map(
    db: Session, viewer: User | None, box: Box, q: str | None, kind: str | None
) -> dict[str, Any]:
    if box.east - box.west > MAX_SIDE or box.north - box.south > MAX_SIDE:
        raise invalid("bbox", "at most 0.1 degrees a side")
    query = select(Provider).where(_OPEN, in_box(box), *_for(db, viewer))
    if kind:
        query = query.where(Provider.kind == kind)
    if q:
        query = query.where(matches(func.ar_tokens(Provider.name), q))
    middle = _nearest_first((box.south + box.north) / 2, (box.west + box.east) / 2, bool(q))
    found = db.scalars(query.order_by(middle, Provider.id).limit(MAX_SHOPS + 1)).all()
    return {"items": _pins(db, viewer, found[:MAX_SHOPS]), "capped": len(found) > MAX_SHOPS}


def _for(db: Session, viewer: User | None) -> list[Any]:
    if viewer is None:
        return []
    return [Provider.id.not_in(blocks.hidden_from(db, viewer))]


def _pins(db: Session, viewer: User | None, shops: Sequence[Provider]) -> list[dict[str, Any]]:
    offers = _live_offers(db, [shop.id for shop in shops]) if viewer else None
    return [
        {
            "id": shop.id,
            "name": shop.name,
            "kind": shop.kind,
            "lat": shop.lat,
            "lng": shop.lng,
            "verified": shop.checked_at is not None,
            "address": shop.address,
            "live_offers": None if offers is None else offers.get(shop.id, 0),
        }
        for shop in shops
    ]


def _live_offers(db: Session, shops: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not shops:
        return {}
    now = clock.utcnow()
    rows = db.execute(
        select(Listing.provider_id, func.count())
        .where(
            Listing.provider_id.in_(shops),
            Listing.status == "active",
            Listing.pickup_end > now,
            verification.offer_is_in_time(now),
        )
        .group_by(Listing.provider_id)
    )
    return {row[0]: row[1] for row in rows}


# --- One street ---------------------------------------------------------------
def on_street(db: Session, viewer: User | None, street: str, lat: float, lng: float) -> Any:
    keys = {street_key(street)}
    # The map may show the English name, while shops are written down in Arabic.
    keys.update(
        db.scalars(
            select(GeoStreet.name_key)
            .where(func.lower(GeoStreet.name_en) == street.strip().lower())
            .limit(20)
        )
    )
    found = db.scalars(
        select(Provider)
        .where(
            _OPEN,
            in_box(around(lat, lng, ON_STREET_KM)),
            Provider.street_key.in_([key for key in keys if key]),
            *_for(db, viewer),
        )
        .order_by(_nearest_first(lat, lng), Provider.id)
        .limit(MAX_SHOPS)
    ).all()
    close = [s for s in found if distance_km(lat, lng, s.lat, s.lng) <= ON_STREET_KM]
    return {"items": _pins(db, viewer, _walk_past(close))}


def _walk_past(shops: list[Provider]) -> list[Provider]:
    """Along the street: by their place on the line that fits them best, from the north."""
    if len(shops) < 3:
        return sorted(shops, key=lambda s: (-s.lat, s.lng))
    lat = sum(s.lat for s in shops) / len(shops)
    lng = sum(s.lng for s in shops) / len(shops)
    scale = math.cos(math.radians(lat))
    spots = [((s.lng - lng) * scale, s.lat - lat) for s in shops]
    across = sum(x * y for x, y in spots)
    angle = math.atan2(2 * across, sum(x * x - y * y for x, y in spots)) / 2
    east, north = math.cos(angle), math.sin(angle)
    if north > 0:
        east, north = -east, -north
    way = {s.id: x * east + y * north for s, (x, y) in zip(shops, spots, strict=True)}
    return sorted(shops, key=lambda s: way[s.id])


# --- Next to a point ----------------------------------------------------------
def near(db: Session, lat: float, lng: float) -> list[dict[str, Any]]:
    """So that nobody puts a shop on the map that already stands there."""
    rows = db.execute(
        select(Provider.id, Provider.name, Provider.kind, Provider.lat, Provider.lng)
        .where(_OPEN, in_box(around(lat, lng, NEAR_KM)))
        .order_by(_nearest_first(lat, lng), Provider.id)
        .limit(MAX_NEAR)
    )
    found = [(distance_km(lat, lng, row.lat, row.lng), row) for row in rows]
    return [
        {"id": row.id, "name": row.name, "kind": row.kind, "distance_m": round(km * 1000)}
        for km, row in found
        if km <= NEAR_KM
    ]


def find(
    db: Session, q: str, governorate: str | None, at: tuple[float, float] | None, limit: int
) -> Sequence[Provider]:
    query = select(Provider).where(_OPEN, matches(func.ar_tokens(Provider.name), q))
    if governorate:
        query = query.where(Provider.governorate == governorate)
    order = _nearest_first(*at, named=True) if at else Provider.checked_at.desc().nulls_last()
    return db.scalars(query.order_by(order, Provider.id).limit(limit)).all()
