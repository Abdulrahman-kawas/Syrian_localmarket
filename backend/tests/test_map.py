"""Pins, clusters and tiles, compared with counting by hand."""

from __future__ import annotations

import random
from typing import Any

import pytest
from sqlalchemy import text

from app.db.session import engine
from app.services import map as offers_map
from tests.conftest import requires_db
from tests.world import World, in_minutes, ok, refused

pytestmark = requires_db

DAMASCUS_BOX = "36.20,33.45,36.35,33.57"


@pytest.fixture(autouse=True)
def _fresh_cache():
    offers_map.cache.clear()


@pytest.fixture
def crowd(clean_tables, client) -> list[Any]:
    from loadtest.seed import fill

    fill(engine, 6000)
    with engine.connect() as connection:
        return list(connection.execute(text("SELECT * FROM listings")).all())


def _view(client, bbox: str, zoom: float, **params: Any) -> dict[str, Any]:
    answer = client.get("/api/v1/map", params={"bbox": bbox, "zoom": zoom, **params})
    assert answer.headers.get("cache-control") == "max-age=30"
    return dict(ok(answer))


def _inside(row: Any, bbox: str) -> bool:
    w, s, e, n = map(float, bbox.split(","))
    return bool(s <= row.public_lat <= n and w <= row.public_lng <= e)


def test_far_out_every_offer_is_in_one_cluster(client, crowd) -> None:
    for zoom in (0, 3, 5, 6, 7.4, 8, 9, 10):
        answer = _view(client, "34,31,44,39", zoom)
        assert answer["mode"] == "clusters" and answer["places"] == []
        assert sum(c["count"] for c in answer["clusters"]) == len(crowd), zoom
        free = sum(r.offer_type == "free" for r in crowd)
        assert sum(c["free_count"] for c in answer["clusters"]) == free
        for cluster in answer["clusters"]:
            west, south, east, north = cluster["bbox"]
            assert west < cluster["lng"] < east and south < cluster["lat"] < north


def test_zooming_in_never_loses_an_offer(client, crowd) -> None:
    rng = random.Random(4)
    for _ in range(25):
        spot = rng.choice(crowd)
        size = rng.choice([0.004, 0.02, 0.1, 0.5])
        w, s = spot.public_lng - size, spot.public_lat - size * 0.7
        box = f"{w},{s},{w + 2 * size},{s + 1.6 * size}"
        zoom = {0.004: 16, 0.02: 14, 0.1: 11, 0.5: 9}[size]
        wanted = [r for r in crowd if _inside(r, box)]
        answer = _view(client, box, zoom)
        if answer["mode"] == "places":
            assert sum(p["listing_count"] for p in answer["places"]) == len(wanted)
            assert len(answer["places"]) <= 300
        else:
            whole = offers_map.Box(*map(float, box.split(",")))
            assert len({(r.public_lat, r.public_lng) for r in wanted}) > 300
            assert all(whole.holds(c["lat"], c["lng"]) for c in answer["clusters"])


def test_filters_apply_to_clusters_and_places(client, crowd) -> None:
    fish = [r for r in crowd if r.category == "fish"]
    answer = _view(client, "34,31,44,39", 6, category="fish")
    found = sum(c["count"] for c in answer["clusters"]) + sum(
        p["listing_count"] for p in answer["places"]
    )
    assert found == len(fish)
    free = _view(client, DAMASCUS_BOX, 12, offer_type="free", q="كبة")
    wanted = [
        r for r in crowd if r.offer_type == "free" and "كبة" in r.title and _inside(r, DAMASCUS_BOX)
    ]
    assert sum(p["listing_count"] for p in free["places"]) == len(wanted) > 0


def test_one_pin_per_shop_and_one_per_household_cell(world: World) -> None:
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop()
    offers = [
        owner.sell(shop["id"], price=price, pickup_end=in_minutes(end))["id"]
        for price, end in (("50", 300), ("20", 100), ("70", 200))
    ]
    first = world.person("ليلى").share(lat=33.5001, lng=36.3001)
    second = world.person("ريم").share(lat=33.5003, lng=36.3004)
    answer = _view(world.client, DAMASCUS_BOX, 13)
    assert answer["mode"] == "places" and answer["clusters"] == []
    pins = {p["kind"]: p for p in answer["places"]}
    assert len(answer["places"]) == 2
    bakery = pins["provider"]
    assert bakery["key"] == shop["id"] and bakery["exact"] is True
    assert (bakery["name"], bakery["provider_kind"]) == ("فرن الحي", "bakery")
    assert (bakery["listing_count"], bakery["free_count"]) == (3, 0)
    assert bakery["from_price"] == "20.00"
    assert bakery["listing_ids"] == [offers[1], offers[2], offers[0]], "closing soonest first"
    homes = pins["home_area"]
    assert homes["name"] is None and homes["exact"] is False
    assert homes["provider_kind"] == "individual"
    assert (homes["listing_count"], homes["free_count"], homes["from_price"]) == (2, 2, None)
    assert set(homes["listing_ids"]) == {first["id"], second["id"]}
    listed = world.client.get(
        "/api/v1/listings", params={"ids": ",".join(homes["listing_ids"])}
    ).json()
    assert len(listed["items"]) == 2


def test_a_place_lists_at_most_twenty_offers(world: World) -> None:
    owner = world.person("سامر")
    shop = owner.open_shop(kind="wholesaler")
    for _ in range(22):
        owner.sell(shop["id"])
    place = _view(world.client, DAMASCUS_BOX, 13)["places"][0]
    assert place["listing_count"] == 22 and len(place["listing_ids"]) == 20


def test_claimed_and_blocked_offers_leave_the_map(world: World) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    listing = giver.share()
    assert len(_view(world.client, DAMASCUS_BOX, 13)["places"]) == 1
    receiver.claim(listing)
    offers_map.cache.clear()
    assert _view(world.client, DAMASCUS_BOX, 13)["places"] == []


@pytest.mark.parametrize(
    "bbox", ["1,2,3", "a,b,c,d", "36,33,35,34", "36,34,37,33", "-200,0,0,10", "nan,1,2,3", ""]
)
def test_bad_boxes(client, clean_tables, bbox: str) -> None:
    answer = client.get("/api/v1/map", params={"bbox": bbox, "zoom": 10})
    assert refused(answer, "VALIDATION_ERROR")["field"] == "bbox"


def test_the_whole_world_at_street_zoom_stays_cheap(client, crowd) -> None:
    answer = _view(client, "-180,-90,180,90", 20)
    assert sum(c["count"] for c in answer["clusters"]) == len(crowd)
    assert len(answer["clusters"]) <= 48 * 16
