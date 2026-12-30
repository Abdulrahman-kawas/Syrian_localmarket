"""Where places are, and what strangers may learn about homes."""

from __future__ import annotations

import json
import math
import re

import pytest

from app.geo import (
    GOVERNORATES,
    distance_km,
    governorate_at,
    home_public_point,
    outlines,
    search_point,
    shown_distance,
    tile_corner,
    tile_of,
)
from app.geo.places import places
from tests.conftest import requires_db
from tests.world import World, ok, refused


# --- Coverage -----------------------------------------------------------------
@pytest.mark.parametrize(
    ("name", "lat", "lng", "supported", "country", "governorate"),
    [
        ("Damascus", 33.5138, 36.2765, True, "SY", "SY-DI"),
        ("Majdal Shams", 33.2686, 35.7711, True, "SY", "SY-QU"),
        ("Masada", 33.2333, 35.7540, True, "SY", "SY-QU"),
        ("Fiq", 32.7790, 35.7000, True, "SY", "SY-QU"),
        ("Jableh", 35.3614, 35.9260, True, "SY", "SY-LA"),
        ("Tartus port", 34.9080, 35.8640, True, "SY", "SY-TA"),
        ("Arwad", 34.8560, 35.8580, True, "SY", "SY-TA"),
        ("Qamishli", 37.0522, 41.2317, True, "SY", "SY-HA"),
        ("Beirut", 33.8938, 35.5018, False, "LB", None),
        ("Gaziantep", 37.0662, 37.3833, False, "TR", None),
        ("Berlin", 52.5200, 13.4050, False, "DE", None),
        ("Mid Mediterranean", 34.5000, 30.0000, False, None, None),
    ],
)
def test_coverage(client, name, lat, lng, supported, country, governorate) -> None:
    answer = ok(client.get("/api/v1/geo/coverage", params={"lat": lat, "lng": lng}))
    assert (answer["supported"], answer["country_code"], answer["governorate"]) == (
        supported,
        country,
        governorate,
    ), name
    named = answer["country_name_ar"] is not None and answer["country_name_en"] is not None
    assert named == (country is not None)


def test_country_names_are_in_both_languages(client) -> None:
    berlin = ok(client.get("/api/v1/geo/coverage", params={"lat": 52.52, "lng": 13.405}))
    assert (berlin["country_name_ar"], berlin["country_name_en"]) == ("ألمانيا", "Germany")
    refused(client.get("/api/v1/geo/coverage", params={"lat": 95, "lng": 0}), "VALIDATION_ERROR")


# --- Seeded places ------------------------------------------------------------
def test_every_place_lies_in_or_near_its_governorate() -> None:
    known = places()
    assert len(known) >= 120
    assert len({p.id for p in known}) == len(known)
    assert {p.governorate for p in known} == set(GOVERNORATES)
    from shapely import get_coordinates, shortest_line
    from shapely.geometry import Point

    for place in known:
        assert re.search("[\u0600-\u06ff]", place.name_ar) and re.search("[A-Za-z]", place.name_en)
        shape = outlines()[place.governorate]
        edge = get_coordinates(shortest_line(shape, Point(place.lng, place.lat)))[0]
        assert distance_km(place.lat, place.lng, edge[1], edge[0]) <= 5, place.name_en


@pytest.mark.parametrize("typed", ["جبله", "جبلة", "Jableh", "jab"])
def test_places_are_found_in_both_languages(client, typed: str) -> None:
    found = ok(client.get("/api/v1/geo/places", params={"q": typed}))
    assert "Jableh" in [p["name_en"] for p in found]


def test_places_of_a_governorate(client) -> None:
    found = ok(client.get("/api/v1/geo/places", params={"governorate": "SY-SU", "limit": 50}))
    assert found and {p["governorate"] for p in found} == {"SY-SU"}
    refused(client.get("/api/v1/geo/places", params={"q": "ا"}), "VALIDATION_ERROR")
    refused(client.get("/api/v1/geo/places", params={"governorate": "LB"}), "VALIDATION_ERROR")


# --- Tiles and distances ------------------------------------------------------
def test_tiles_match_the_usual_map_grid() -> None:
    # Damascus at zoom 10, as any slippy map numbers it.
    x, y = tile_of(33.5138, 36.2765)
    assert (x >> 10, y >> 10) == (615, 410)
    north, west = tile_corner(615, 410, 10)
    south, east = tile_corner(616, 411, 10)
    assert south < 33.5138 < north and west < 36.2765 < east
    assert tile_of(90, 180) == (2**20 - 1, 0) and tile_of(-90, -180) == (0, 2**20 - 1)


def test_search_point_moves_less_than_a_metre_and_never_changes() -> None:
    import uuid

    for _ in range(200):
        key = uuid.uuid4()
        moved = search_point(key, 33.5, 36.3)
        assert moved == search_point(key, 33.5, 36.3)
        assert distance_km(33.5, 36.3, *moved) * 1000 < 0.72


def test_household_grid_and_rounding() -> None:
    lat, lng = 33.513807, 36.276528
    seen = home_public_point(lat, lng)
    assert seen == (
        round((math.floor(lat / 0.0045) + 0.5) * 0.0045, 6),
        round((math.floor(lng / 0.0054) + 0.5) * 0.0054, 6),
    )
    assert home_public_point(lat + 0.0001, lng + 0.0001) == seen
    assert [shown_distance(m, exact=False) for m in (0, 499, 740, 760, 1300)] == [
        500,
        500,
        500,
        1000,
        1500,
    ]
    assert [shown_distance(m, exact=True) for m in (0, 4, 6, 1234)] == [0, 0, 10, 1230]


def test_centres_lie_in_their_governorate() -> None:
    for governorate in GOVERNORATES.values():
        assert governorate_at(governorate.lat, governorate.lng) == governorate.code


# --- Privacy ------------------------------------------------------------------
def _coordinates(value: object) -> set[tuple[float, float]]:
    """Every lat/lng pair anywhere in an answer."""
    found: set[tuple[float, float]] = set()
    if isinstance(value, dict):
        if isinstance(value.get("lat"), int | float) and isinstance(value.get("lng"), int | float):
            found.add((value["lat"], value["lng"]))
        for inner in value.values():
            found |= _coordinates(inner)
    elif isinstance(value, list):
        for inner in value:
            found |= _coordinates(inner)
    return found


@requires_db
def test_a_homes_exact_point_is_nowhere_before_acceptance(world: World) -> None:
    lat, lng, note = 33.513807, 36.276528, "بناية الياسمين، طابق تالت"
    giver, receiver, stranger = world.person("ليلى"), world.person(), world.person("ريم")
    listing = giver.share(lat=lat, lng=lng, address_note=note)
    claim = receiver.claim(listing)
    near = {"lat": 33.5138, "lng": 36.2765}
    box = {"bbox": "36.2,33.4,36.4,33.6", "zoom": 15}
    ids = {"ids": listing["id"]}
    provider_id = listing["provider"]["id"]
    asks = [
        ("/listings", near),
        ("/listings", {}),
        ("/listings", ids),
        ("/map", box),
        (f"/listings/{listing['id']}", near),
        (f"/providers/{provider_id}", {}),
        (f"/claims/{claim['id']}", {}),
        ("/claims", {}),
        ("/users/me", {}),
    ]
    # Another portion, so that the offer also shows up in the feed and on the map.
    open_offer = giver.share(lat=lat, lng=lng, address_note=note, title="كبة")
    asks.append((f"/listings/{open_offer['id']}", {}))

    def scan(person, allowed: bool) -> None:
        for path, params in asks:
            answer = person.request("GET", path, params=params)
            if answer.status_code == 403:
                continue
            raw = answer.text
            leaked = "33.5138" in raw.replace("33.51375", "") or "36.27652" in raw or note in raw
            assert not leaked or (allowed and path.startswith("/claims")), (path, raw)
            for header in answer.headers.values():
                assert "33.5138" not in header
            # Everything shown is the centre of the cell, not merely a rounded point.
            shown = _coordinates(json.loads(raw))
            if not (allowed and path.startswith("/claims")):
                assert shown <= {home_public_point(lat, lng)}, path

    scan(stranger, False)
    scan(receiver, False)
    for person in (stranger, receiver):
        assert person.get(f"/listings/{listing['id']}")["address_note"] is None
    assert ok(giver.act(claim, "accept"))["pickup"]["lat"] == lat
    released = receiver.see(claim)["pickup"]
    assert (released["lat"], released["lng"], released["address_note"]) == (lat, lng, note)
    scan(receiver, True)
    scan(stranger, False)
    ok(receiver.act(claim, "cancel"))
    scan(receiver, False)


@requires_db
def test_distance_to_a_home_is_measured_from_the_cell_and_coarse(world: World) -> None:
    listing = world.person("ليلى").share()
    for offset in (0.0, 0.001, 0.004, 0.02):
        params = {"lat": 33.5138 + offset, "lng": 36.2765}
        card = ok(world.client.get("/api/v1/listings", params=params))["items"][0]
        public = home_public_point(33.513807, 36.276528)
        metres = distance_km(params["lat"], params["lng"], *public) * 1000
        assert card["distance_m"] == max(500, round(metres / 500) * 500)
        assert card["location_exact"] is False and card["provider"]["name"] is None
    assert ok(world.client.get(f"/api/v1/listings/{listing['id']}"))["distance_m"] is None
