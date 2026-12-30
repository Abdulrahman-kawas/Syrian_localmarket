"""Where a point is: governorate, country, nearest town. All in memory, no database.

Outlines: geoBoundaries (Syrian governorates) and Natural Earth (country names only).
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import shapely
from shapely.geometry import MultiPolygon, Point, Polygon

_HERE = Path(__file__).parent
_KM_PER_DEGREE = 111.32
# People on the border, on a pier or on a beach still belong to the nearest governorate.
BORDER_TOLERANCE_KM = 5.0
COAST_TOLERANCE_KM = 10.0


@dataclass(frozen=True)
class Governorate:
    code: str
    name_ar: str
    name_en: str
    lat: float
    lng: float


GOVERNORATES: dict[str, Governorate] = {
    g.code: g
    for g in (
        Governorate("SY-DI", "دمشق", "Damascus", 33.5102, 36.2913),
        Governorate("SY-RD", "ريف دمشق", "Rif Dimashq", 33.5718, 36.4027),
        Governorate("SY-HL", "حلب", "Aleppo", 36.2012, 37.1612),
        Governorate("SY-HI", "حمص", "Homs", 34.7240, 36.7256),
        Governorate("SY-HM", "حماة", "Hama", 35.1318, 36.7578),
        Governorate("SY-LA", "اللاذقية", "Latakia", 35.5312, 35.7909),
        Governorate("SY-TA", "طرطوس", "Tartus", 34.8890, 35.8866),
        Governorate("SY-ID", "إدلب", "Idlib", 35.9306, 36.6339),
        Governorate("SY-RA", "الرقة", "Raqqa", 35.9528, 39.0079),
        Governorate("SY-DY", "دير الزور", "Deir ez-Zor", 35.3359, 40.1408),
        Governorate("SY-HA", "الحسكة", "Hasakah", 36.5024, 40.7477),
        Governorate("SY-DR", "درعا", "Daraa", 32.6189, 36.1021),
        Governorate("SY-SU", "السويداء", "Suwayda", 32.7090, 36.5695),
        Governorate("SY-QU", "القنيطرة", "Quneitra", 33.1260, 35.8246),
    )
}
DEFAULT_GOVERNORATE = "SY-DI"


@dataclass(frozen=True)
class Country:
    code: str | None
    name_ar: str | None
    name_en: str | None


@dataclass(frozen=True)
class Coverage:
    supported: bool
    country: Country | None
    governorate: str | None


@dataclass(frozen=True)
class Area:
    name_ar: str
    name_en: str


def _polygons(parts: Any) -> MultiPolygon:
    return MultiPolygon([Polygon(rings[0], rings[1:]) for rings in parts])


@lru_cache(maxsize=1)
def outlines() -> dict[str, MultiPolygon]:
    raw = json.loads((_HERE / "governorates.json").read_text(encoding="utf-8"))
    shapes = {code: _polygons(parts) for code, parts in raw.items()}
    for shape in shapes.values():
        shapely.prepare(shape)
    return shapes


@lru_cache(maxsize=1)
def _countries() -> tuple[shapely.STRtree, list[Country]]:
    raw = json.loads((_HERE / "countries.json").read_text(encoding="utf-8"))
    names = [Country(row["code"], row["ar"], row["en"]) for row in raw]
    return shapely.STRtree([_polygons(row["polygons"]) for row in raw]), names


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance."""
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lng / 2) ** 2
    )
    return 6371.0088 * 2 * math.asin(math.sqrt(min(1.0, a)))


def governorate_at(lat: float, lng: float) -> str | None:
    """The governorate containing the point, or the nearest one within the tolerance."""
    point = Point(lng, lat)
    shapes = outlines()
    for code, shape in shapes.items():
        if shape.covers(point):
            return code
    near: list[tuple[float, str]] = []
    for code, shape in shapes.items():
        edge = shapely.get_coordinates(shapely.shortest_line(shape, point))[0]
        km = distance_km(lat, lng, float(edge[1]), float(edge[0]))
        if km <= BORDER_TOLERANCE_KM:
            near.append((km, code))
    return min(near)[1] if near else None


def coverage(lat: float, lng: float, supported_countries: list[str]) -> Coverage:
    """Governorates come first, so the Golan and the coast are never called abroad."""
    governorate = governorate_at(lat, lng)
    if governorate is not None:
        syria = next(c for c in _countries()[1] if c.code == "SY")
        return Coverage("SY" in supported_countries, syria, governorate)
    country = _country_at(lat, lng)
    if country is None:
        return Coverage(False, None, None)
    return Coverage(country.code in supported_countries, country, None)


def _country_at(lat: float, lng: float) -> Country | None:
    """The country around the point, or the nearest one when it lies just off a coast.

    The outlines are coarse: Beirut's sea front is outside its own country in them.
    """
    tree, names = _countries()
    point = Point(lng, lat)
    hits = tree.query(point, predicate="intersects")
    if len(hits):
        return names[int(hits[0])]
    degrees = COAST_TOLERANCE_KM / _KM_PER_DEGREE / max(math.cos(math.radians(lat)), 0.1)
    for index in tree.query_nearest(point, max_distance=degrees, all_matches=False):
        shape = tree.geometries[int(index)]
        edge = shapely.get_coordinates(shapely.shortest_line(shape, point))[0]
        if distance_km(lat, lng, float(edge[1]), float(edge[0])) <= COAST_TOLERANCE_KM:
            return names[int(index)]
    return None


def area_name(lat: float, lng: float, governorate: str) -> Area:
    """The nearest known town or quarter within 5 km, else the governorate."""
    from app.geo.places import nearest_place

    place = nearest_place(lat, lng, within_km=5.0)
    if place is not None:
        return Area(place.name_ar, place.name_en)
    region = GOVERNORATES[governorate]
    return Area(region.name_ar, region.name_en)


# --- Map tiles ----------------------------------------------------------------
TILE_ZOOM = 20


def tile_of(lat: float, lng: float) -> tuple[int, int]:
    """Web Mercator tile of zoom 20. Shifted right by n it is the tile of zoom 20 - n."""
    size = 1 << TILE_ZOOM
    limited = min(max(lat, -85.0511), 85.0511)
    x = (lng + 180) / 360 * size
    y = (1 - math.asinh(math.tan(math.radians(limited))) / math.pi) / 2 * size
    return min(max(int(x), 0), size - 1), min(max(int(y), 0), size - 1)


def tile_corner(x: float, y: float, zoom: int) -> tuple[float, float]:
    """Latitude and longitude of the north-west corner of a tile, or of a point inside."""
    size = 1 << zoom
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / size))))
    return lat, x / size * 360 - 180


def search_point(key: uuid.UUID, lat: float, lng: float) -> tuple[float, float]:
    """The point moved by under a metre, always the same way for the same key.

    Neighbours that share a public point still get different distances, so the feed can
    continue "after 812.4371 m" without losing or repeating anybody.
    """
    digest = hashlib.sha256(key.bytes).digest()
    north = int.from_bytes(digest[:6], "big") / 2**48 - 0.5
    east = int.from_bytes(digest[6:12], "big") / 2**48 - 0.5
    metre = 1 / (_KM_PER_DEGREE * 1000)
    return lat + north * metre, lng + east * metre / math.cos(math.radians(lat))


# --- Household privacy -------------------------------------------------------
_CELL_LAT = 0.0045
_CELL_LNG = 0.0054


def home_cell(lat: float, lng: float) -> tuple[int, int]:
    return math.floor(lat / _CELL_LAT), math.floor(lng / _CELL_LNG)


def home_public_point(lat: float, lng: float) -> tuple[float, float]:
    """Centre of the 500 m cell a home lies in: all anybody sees before acceptance."""
    row, column = home_cell(lat, lng)
    return round((row + 0.5) * _CELL_LAT, 6), round((column + 0.5) * _CELL_LNG, 6)


def shown_distance(metres: float, *, exact: bool) -> int:
    if exact:
        return round(metres / 10) * 10
    return max(500, round(metres / 500) * 500)
