"""Fill an empty database with realistic offers all over Syria.

    DATABASE_URL=...lm_bench python -m loadtest.seed --listings 300000

Offers gather around towns in proportion to their size, seven of ten come from
businesses, and every row is computed with the same functions as the app's own.
"""

from __future__ import annotations

import argparse
import csv
import io
import math
import random
import sys
import time
import uuid
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Engine, text

from app.core import clock
from app.core.ids import uuid7
from app.geo import area_name, governorate_at, home_public_point, search_point, tile_of
from app.geo.places import Place, places

# Rough weight of a governorate, so that the big cities carry most offers.
_WEIGHT = {
    "SY-DI": 18,
    "SY-RD": 16,
    "SY-HL": 22,
    "SY-HI": 9,
    "SY-HM": 8,
    "SY-LA": 6,
    "SY-TA": 4,
    "SY-ID": 6,
    "SY-RA": 3,
    "SY-DY": 3,
    "SY-HA": 5,
    "SY-DR": 4,
    "SY-SU": 2,
    "SY-QU": 1,
}
_SPREAD_KM = {1: 4.0, 2: 1.5, 3: 0.8}
_BUSINESS_KINDS = ("bakery", "restaurant", "grocery", "supermarket", "sweets", "produce")
_BIG_KINDS = ("factory", "warehouse", "wholesaler")
FOOD = (
    ("خبز عربي طازج", "bread"),
    ("كعك بسمسم", "bread"),
    ("بندورة بلدية", "vegetables"),
    ("خيار وبقدونس", "vegetables"),
    ("تفاح سكري", "fruit"),
    ("رز بفول", "cooked"),
    ("كبة مقلية", "cooked"),
    ("شوربة عدس", "cooked"),
    ("بقلاوة مشكلة", "sweets"),
    ("لبنة وجبنة عكاوي", "dairy_eggs"),
    ("فروج مشوي", "meat"),
    ("سمك مقلي", "fish"),
    ("برغل وحمص حب", "pantry"),
    ("مربى مشمش", "packaged"),
    ("بازلا مجمدة", "frozen"),
    ("عصير برتقال", "drinks"),
    ("فستق حلبي", "snacks"),
    ("سلة خضرة منوعة", "mixed_box"),
)


def _towns(rng: random.Random, count: int) -> list[Place]:
    everywhere = places()
    share = dict.fromkeys(_WEIGHT, 0.0)
    for place in everywhere:
        share[place.governorate] += 1 / place.size
    weights = [_WEIGHT[p.governorate] / share[p.governorate] / p.size for p in everywhere]
    return rng.choices(everywhere, weights, k=count)


def _near(rng: random.Random, town: Place) -> tuple[float, float, str]:
    """A point around the town that is certainly in Syria."""
    spread = _SPREAD_KM[town.size]
    for _ in range(20):
        lat = round(town.lat + rng.gauss(0, spread) / 111.32, 6)
        lng = round(
            town.lng + rng.gauss(0, spread) / (111.32 * math.cos(math.radians(town.lat))), 6
        )
        governorate = governorate_at(lat, lng)
        if governorate:
            return lat, lng, governorate
    return town.lat, town.lng, town.governorate


def rows(count: int, now: datetime, seed: int = 1) -> Iterator[tuple[str, dict[str, Any]]]:
    """(table, row) for people, providers and ``count`` active listings."""
    rng = random.Random(seed)  # noqa: S311 - repeatable data
    owner = uuid7()
    yield "users", {
        "id": owner,
        "first_name": "حمل",
        "last_name": "تجربة",
        "password_hash": "!",
        "locale": "ar",
        "role": "user",
        "verified_at": now,
        "created_at": now,
    }
    made = 0
    for town in _towns(rng, count):
        if made >= count:
            return
        lat, lng, governorate = _near(rng, town)
        home = rng.random() < 0.72
        big = not home and rng.random() < 0.05
        kind = "individual" if home else rng.choice(_BIG_KINDS if big else _BUSINESS_KINDS)
        name = None if home else f"{'معمل' if big else 'محل'} {town.name_ar} {rng.randrange(999)}"
        seen = home_public_point(lat, lng) if home else (lat, lng)
        area = area_name(*seen, governorate)
        # A household belongs to one person, so each one brings its owner along.
        person = uuid7() if home else owner
        if home:
            yield "users", {
                "id": person,
                "first_name": "بيت",
                "last_name": "تجربة",
                "password_hash": "!",
                "locale": "ar",
                "role": "user",
                "verified_at": now,
                "created_at": now,
            }
        provider = uuid7()
        trust = _trust(rng, now, home)
        checked = trust["checked_at"] is not None
        common = {
            "governorate": governorate,
            "area_ar": area.name_ar,
            "area_en": area.name_en,
            "lat": lat,
            "lng": lng,
        }
        yield "providers", {
            "id": provider,
            "owner_id": person,
            "kind": kind,
            "name": name,
            "phone_public": not home,
            "created_at": now,
            **trust,
            **common,
        }
        for _ in range(rng.randint(1, 2) if home else rng.randint(1, 40 if big else 12)):
            if made >= count:
                return
            made += 1
            listing = _listing(rng, now, person, provider, kind, name, seen, common)
            yield "listings", listing | {"provider_checked": checked, "title_counted": True}


def _trust(rng: random.Random, now: datetime, home: bool) -> dict[str, Any]:
    """Half of the shops are checked; most givers have handed something over before."""
    checked = not home and rng.random() < 0.5
    deals = int(rng.expovariate(1 / (4 if home else 60)))
    return {
        "handovers_count": deals,
        "deals_count": deals,
        "people_count": min(deals, int(deals * rng.uniform(0.4, 1)) + 1),
        "last_deal_at": now - timedelta(hours=rng.randrange(1, 2000)) if deals else None,
        "checked_at": now - timedelta(days=rng.randrange(1, 60)) if checked else None,
        "verify_from": None if home else now,
    }


def _listing(
    rng: random.Random,
    now: datetime,
    person: uuid.UUID,
    provider: uuid.UUID,
    kind: str,
    name: str | None,
    seen: tuple[float, float],
    common: dict[str, Any],
) -> dict[str, Any]:
    home = kind == "individual"
    title, category = rng.choice(FOOD)
    free = home or rng.random() < 0.05
    original = rng.randrange(20, 2000)
    price = round(original * rng.uniform(0.2, 0.9), 2)
    key = uuid7()
    geo_lat, geo_lng = search_point(key, *seen)
    tile_x, tile_y = tile_of(*seen)
    return {
        "id": key,
        "provider_id": provider,
        "created_by": person,
        "provider_name": name,
        "provider_kind": kind,
        "offer_type": "free" if free else "sale",
        "status": "active",
        "title": title,
        "category": category,
        "contains": "{}",
        "media_ids": "{}",
        "price": None if free else f"{price:.2f}",
        "original_price": None if free else f"{original:.2f}",
        "discount_percent": None if free else math.floor((1 - price / original) * 100),
        "qty_total": rng.randint(1, 10),
        "qty_reserved": 0,
        "qty_handed": 0,
        "pickup_start": now - timedelta(hours=1),
        "pickup_end": now + timedelta(minutes=rng.randrange(30, 24 * 60 if home else 7 * 24 * 60)),
        "hold_minutes": 60 if free else None,
        "pickup_place": "landmark" if home else "premises",
        "auto_accept": not home,
        "silent_count": 0,
        "public_lat": seen[0],
        "public_lng": seen[1],
        "geo": f"SRID=4326;POINT({geo_lng:.9f} {geo_lat:.9f})",
        "tile_x": tile_x,
        "tile_y": tile_y,
        "created_at": now - timedelta(seconds=rng.randrange(86_400)),
        **common,
    }


def fill(engine: Engine, count: int, now: datetime | None = None) -> None:
    """COPY everything in, in chunks, in the order foreign keys need."""
    connection = engine.raw_connection()
    buffers: dict[str, list[dict[str, Any]]] = {"users": [], "providers": [], "listings": []}

    def flush() -> None:
        cursor: Any = connection.cursor()
        with cursor:
            for table, waiting in buffers.items():
                if not waiting:
                    continue
                columns = list(waiting[0])
                page = io.StringIO()
                writer = csv.writer(page)
                writer.writerows([row[column] for column in columns] for row in waiting)
                page.seek(0)
                names = ", ".join(columns)
                cursor.copy_expert(f"COPY {table} ({names}) FROM STDIN (FORMAT csv)", page)
                waiting.clear()

    try:
        for table, row in rows(count, now or clock.utcnow()):
            buffers[table].append(row)
            if len(buffers["listings"]) >= 10_000:
                flush()
        flush()
        connection.commit()
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--listings", type=int, default=300_000)
    count = parser.parse_args().listings
    from app.db.session import engine

    if "bench" not in (engine.url.database or ""):
        sys.exit("Refusing: the database name must contain 'bench'")
    with engine.connect() as connection:
        if connection.scalar(text("SELECT EXISTS (SELECT FROM listings)")):
            sys.exit("Refusing: the database already holds listings")
    started = time.monotonic()
    fill(engine, count)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("SET statement_timeout = 0"))
        connection.execute(text("VACUUM ANALYZE"))
    print(f"{count} listings in {time.monotonic() - started:.0f} s")


if __name__ == "__main__":
    main()
