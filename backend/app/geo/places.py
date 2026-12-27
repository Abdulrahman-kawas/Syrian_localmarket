"""Syrian towns and city quarters, for naming an area and for moving the map."""

from __future__ import annotations

import csv
import math
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.arabic import tokens
from app.geo import distance_km

_FILE = Path(__file__).parent / "places.csv"
_NAMESPACE = uuid.UUID("5f0c1f6e-52a0-4d0b-9f43-6b1a3f0a7c11")


@dataclass(frozen=True)
class Place:
    id: uuid.UUID
    name_ar: str
    name_en: str
    governorate: str
    lat: float
    lng: float
    size: int  # 1 = city, 2 = town, 3 = quarter or village
    terms: frozenset[str]


@lru_cache(maxsize=1)
def places() -> tuple[Place, ...]:
    with _FILE.open(encoding="utf-8", newline="") as handle:
        return tuple(
            Place(
                id=uuid.uuid5(_NAMESPACE, f"{row['governorate']}|{row['name_en']}"),
                name_ar=row["name_ar"],
                name_en=row["name_en"],
                governorate=row["governorate"],
                lat=float(row["lat"]),
                lng=float(row["lng"]),
                size=int(row["size"]),
                terms=frozenset(tokens(f"{row['name_ar']} {row['name_en']}")),
            )
            for row in csv.DictReader(handle)
        )


def nearest_place(lat: float, lng: float, *, within_km: float) -> Place | None:
    # One degree is about 111 km; skip the exact formula for everything clearly far.
    margin = within_km / 111 * 1.05
    margin_lng = margin / math.cos(math.radians(lat))
    best: tuple[float, Place] | None = None
    for place in places():
        if abs(place.lat - lat) > margin or abs(place.lng - lng) > margin_lng:
            continue
        km = distance_km(lat, lng, place.lat, place.lng)
        if km <= within_km and (best is None or km < best[0]):
            best = (km, place)
    return best[1] if best else None


def find_places(query: str | None, governorate: str | None, limit: int) -> list[Place]:
    """Every typed word must start some word of the name; bigger places first."""
    wanted = [w for w in tokens(query or "") if w]
    # tokens() yields a word with and without its article; any one form may match.
    groups = _query_groups(query or "") if wanted else []
    found = [
        place
        for place in places()
        if (governorate is None or place.governorate == governorate)
        and all(
            any(term.startswith(form) for form in group for term in place.terms) for group in groups
        )
    ]
    found.sort(key=lambda p: (p.size, p.name_en))
    return found[:limit]


def _query_groups(query: str) -> list[set[str]]:
    return [group for group in (tokens(word) for word in query.split()) if group]
