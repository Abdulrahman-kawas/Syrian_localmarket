"""What lies under a pin, and finding a place by its name (contract 19.2 and 19.3).

Only our own database is asked: no outside service learns where somebody stands.
"""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy import Double, Float, func, literal, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.address import street_key
from app.core.arabic import phrase
from app.core.config import settings
from app.core.ids import uuid7
from app.geo import area_name, coverage, distance_km
from app.geo.places import find_places, nearest_place, places
from app.models import GeoStreet, Provider
from app.services import shops

STREET_M = 60
MAX_STREETS = 3
# A quarter is named only when its middle is about this close.
_QUARTER_KM = 1.2
# A shop on a street that is known within this distance teaches nothing new.
_KNOWN_M = 150
_SEARCH_LENGTH = 240
# Half the length of the line that stands for a street known from a shop, in degrees.
_SHORT = 0.00015


def search_text(name_ar: str, name_en: str | None) -> str:
    return phrase(f"{name_ar} {name_en or ''}")[:_SEARCH_LENGTH]


# --- Under the pin ------------------------------------------------------------
def address(db: Session, lat: float, lng: float) -> dict[str, Any]:
    found = coverage(lat, lng, settings.supported_countries)
    if not found.supported or found.governorate is None:
        return {
            "supported": False,
            "governorate": None,
            "place": None,
            "quarter": None,
            "streets": [],
            "near": [],
        }
    place = area_name(lat, lng, found.governorate)
    return {
        "supported": True,
        "governorate": found.governorate,
        "place": {"name_ar": place.name_ar, "name_en": place.name_en},
        "quarter": _quarter(lat, lng),
        "streets": _under(db, lat, lng, STREET_M, MAX_STREETS),
        "near": shops.near(db, lat, lng),
    }


def _quarter(lat: float, lng: float) -> str | None:
    place = nearest_place(lat, lng, within_km=_QUARTER_KM)
    return place.name_ar if place and place.size == 3 else None


def _under(db: Session, lat: float, lng: float, metres: int, limit: int) -> list[dict[str, Any]]:
    """The streets here, nearest first, each once."""
    box = shops.around(lat, lng, metres / 1000)
    frame = func.ST_MakeEnvelope(box.west, box.south, box.east, box.north, 4326)
    here = func.Geography(func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326))
    away = func.ST_Distance(func.Geography(GeoStreet.geom), here, type_=Double).label("away")
    rows = db.execute(
        select(GeoStreet.name_key, GeoStreet.name_ar, GeoStreet.name_en, away)
        .where(GeoStreet.geom.op("&&", is_comparison=True)(frame))
        .order_by(away, GeoStreet.name_key)
        .limit(50)
    )
    streets: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.away <= metres and row.name_key not in streets:
            streets[row.name_key] = {
                "name_ar": row.name_ar,
                "name_en": row.name_en,
                "distance_m": round(row.away),
            }
    return list(streets.values())[:limit]


def nearest(db: Session, lat: float, lng: float, metres: int) -> tuple[str, float, float] | None:
    """The closest street with a name, and where it passes."""
    box = shops.around(lat, lng, metres / 1000)
    frame = func.ST_MakeEnvelope(box.west, box.south, box.east, box.north, 4326)
    here = func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326)
    spot = func.ST_ClosestPoint(GeoStreet.geom, here)
    row = db.execute(
        select(GeoStreet.name_ar, func.ST_Y(spot, type_=Double), func.ST_X(spot, type_=Double))
        .where(GeoStreet.geom.op("&&", is_comparison=True)(frame))
        .order_by(GeoStreet.geom.op("<->", return_type=Double)(here), GeoStreet.id)
        .limit(1)
    ).first()
    return (row[0], round(row[1], 6), round(row[2], 6)) if row else None


# --- By name ------------------------------------------------------------------
_KINDS = {"place": 0, "street": 1, "shop": 2}


def search(
    db: Session, q: str, governorate: str | None, at: tuple[float, float] | None, limit: int
) -> list[dict[str, Any]]:
    """Places, streets and shops. What begins with the words comes first, then what is
    nearer; none of the three may push the others out."""
    share = max(1, math.ceil(limit * 0.6))
    hits = [
        *_places(q, governorate, at, share),
        *_streets(db, q, governorate, at, share),
        *_shops(db, q, governorate, at, share),
    ]
    begins = street_key(q) or ""

    def order(hit: dict[str, Any]) -> tuple[bool, int, float]:
        names = (street_key(hit["name_ar"]), street_key(hit["name_en"]))
        first = any((name or "").startswith(begins) for name in names)
        away = distance_km(*at, hit["lat"], hit["lng"]) if at else 0.0
        return (not first, _KINDS[hit["type"]], away)

    return sorted(hits, key=order)[:limit]


def _hit(kind: str, row: Any, area: dict[str, str], lat: float, lng: float) -> dict[str, Any]:
    return {
        "type": kind,
        "id": row.id,
        "name_ar": row.name if kind == "shop" else row.name_ar,
        "name_en": None if kind == "shop" else row.name_en,
        "area": area,
        "governorate": row.governorate,
        "lat": lat,
        "lng": lng,
    }


def _places(
    q: str, governorate: str | None, at: tuple[float, float] | None, limit: int
) -> list[dict[str, Any]]:
    found = find_places(q, governorate, len(places()))
    if at:
        found.sort(key=lambda p: (p.size, distance_km(*at, p.lat, p.lng)))
    return [
        _hit("place", p, {"name_ar": p.name_ar, "name_en": p.name_en}, p.lat, p.lng)
        for p in found[:limit]
    ]


def _streets(
    db: Session, q: str, governorate: str | None, at: tuple[float, float] | None, limit: int
) -> list[dict[str, Any]]:
    words = street_key(q)
    if not words:
        return []
    likeness = func.word_similarity(words, GeoStreet.search, type_=Float)
    # Where to fly to: the nearest point of the street, or its middle.
    here = func.ST_SetSRID(func.ST_MakePoint(at[1], at[0]), 4326) if at else None
    spot = (
        func.ST_ClosestPoint(GeoStreet.geom, here)
        if at
        else func.ST_ClosestPoint(GeoStreet.geom, func.ST_Centroid(GeoStreet.geom))
    )
    query = select(
        GeoStreet,
        func.ST_Y(spot, type_=Double).label("lat"),
        func.ST_X(spot, type_=Double).label("lng"),
    ).where(literal(words).op("<%", is_comparison=True)(GeoStreet.search))
    if governorate:
        query = query.where(GeoStreet.governorate == governorate)
    order: list[Any] = [func.round(likeness.op("*")(5)).desc()]
    if at:
        order.append(GeoStreet.geom.op("<->", return_type=Double)(here))
    rows = db.execute(query.order_by(*order, GeoStreet.id).limit(limit))
    return [
        _hit(
            "street",
            row.GeoStreet,
            {"name_ar": row.GeoStreet.area_ar, "name_en": row.GeoStreet.area_en},
            round(row.lat, 6),
            round(row.lng, 6),
        )
        for row in rows
    ]


def _shops(
    db: Session, q: str, governorate: str | None, at: tuple[float, float] | None, limit: int
) -> list[dict[str, Any]]:
    return [
        _hit("shop", shop, {"name_ar": shop.area_ar, "name_en": shop.area_en}, shop.lat, shop.lng)
        for shop in shops.find(db, q, governorate, at, limit)
    ]


# --- The map learns -----------------------------------------------------------
def learn(db: Session, shop: Provider) -> None:
    """An administrator agreed to this shop, so its street may be offered to the neighbours."""
    name = (shop.address or {}).get("street")
    key = street_key(name)
    if not name or not key:
        return
    box = shops.around(shop.lat, shop.lng, _KNOWN_M / 1000)
    frame = func.ST_MakeEnvelope(box.west, box.south, box.east, box.north, 4326)
    known = db.scalars(
        update(GeoStreet)
        .where(GeoStreet.name_key == key, GeoStreet.geom.op("&&", is_comparison=True)(frame))
        .values(uses=GeoStreet.uses + 1)
        .returning(GeoStreet.id)
        .execution_options(synchronize_session=False)
    ).all()
    if known:
        return
    west, east = shop.lng - _SHORT, shop.lng + _SHORT
    db.execute(
        insert(GeoStreet).values(
            id=uuid7(),
            name_ar=name,
            name_en=None,
            name_key=key,
            search=search_text(name, None),
            governorate=shop.governorate,
            area_ar=shop.area_ar,
            area_en=shop.area_en,
            geom=f"SRID=4326;MULTILINESTRING(({west} {shop.lat},{east} {shop.lat}))",
            source="shops",
            uses=1,
        )
    )
