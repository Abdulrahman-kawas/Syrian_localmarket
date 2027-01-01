"""What somebody sees who has not signed in (contract 18.2, items 60 and 61)."""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Iterator
from typing import Any

import pytest

from app.core.config import settings
from app.geo import GOVERNORATES
from app.services import teasers
from tests.conftest import requires_db
from tests.test_privacy import _operations, _questions, build  # noqa: F401 - a fixture
from tests.world import ALEPPO, World, in_minutes, ok, refused

pytestmark = requires_db

# Everything that answers without a token. A new route belongs here only on purpose.
PUBLIC = {
    "GET /health/live",
    "GET /health/ready",
    "GET /config",
    "GET /categories",
    "GET /governorates",
    "GET /geo/address",
    "GET /geo/coverage",
    "GET /geo/places",
    "GET /geo/search",
    "GET /keeper/{link}",
    "GET /products",
    "GET /public/invoices/{code}",
    "GET /public/map",
    "GET /public/offers",
    "GET /public/offers/{listing_id}",
    "GET /shops",
    "GET /shops/on-street",
    "POST /auth/email/start",
    "POST /auth/email/verify",
    "POST /auth/google",
    "POST /auth/login",
    "POST /auth/logout",
    "POST /auth/password/forgot",
    "POST /auth/password/reset",
    "POST /auth/refresh",
    "POST /auth/resend",
    "POST /auth/signup",
    "POST /auth/verify",
    "POST /complaints",
    "POST /keeper/{link}/handover",
}
# Where a point or a price is about Syria or a shop, and not about an offer. What the shops
# on the map may say is checked in test_streets.py.
REFERENCE = {
    name
    for name in PUBLIC
    if re.match(r"GET /(health|config|categ|govern|geo|products|shops)", name)
}
TEASER = {
    "id",
    "offer_type",
    "title",
    "category",
    "image",
    "governorate",
    "area",
    "discount_percent",
    "expiry_date",
    "expiry_class",
    "pickup_end",
    "delivers",
    "ships",
}


def _keys(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from _keys(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _keys(inner)


def _operation(method: str, path: str) -> str:
    """The name of the route that answers this path, fixed words before parameters."""
    names = sorted((name for name, _ in _operations()), key=lambda name: name.count("{"))
    for name in names:
        if re.fullmatch(re.sub(r"\{\w+\}", "[^/]+", name), f"{method} {path}"):
            return name
    raise AssertionError(path)


def _offers(world: World, **params: Any) -> dict[str, Any]:
    """Asked anew, as a server does that starts a minute later."""
    teasers.forget()
    found: dict[str, Any] = ok(world.client.get("/api/v1/public/offers", params=params))
    return found


# --- Every route --------------------------------------------------------------
def test_no_visitor_learns_a_price_a_giver_or_a_place(build) -> None:  # noqa: F811
    scene = build(True)
    world = scene.world
    baker, rasha = world.person("زعفران"), world.person("رشا")
    shop = baker.open_shop(
        name="مخبز المنارة",
        lat=33.517713,
        lng=36.291377,
        address_note="جنب الفوال",
        phone="0944777123",
        phone_public=True,
    )
    scene.keep("provider_id", "secret shop", shop)
    pie: dict[str, Any] = {"title": "فطيرة", "description": "سر المهنة", "price": "43.25"}
    pie |= {"original_price": "91.75", "quantity": 37}
    scene.keep("listing_id", "secret offer", baker.sell(shop["id"], **pie))
    home: dict[str, Any] = {
        "lat": 33.541119,
        "lng": 36.311179,
        "address_note": "بناية الورد",
        "quantity": 9,
    }
    scene.keep("listing_id", "secret meal", rasha.share(title="كبسة", **home))

    secrets = ["43.25", "91.75", "المنارة", "الفوال", "777123", "سر المهنة", "الورد", "رشا"]
    secrets += ["33.51", "36.29", "33.54", "36.31", *scene.ids["user_id"]]
    answered, seen = set(), 0
    for label, method, path, query, body in _questions(scene):
        teasers.forget()
        prefix = "" if path.startswith("/health") else "/api/v1"
        more: dict[str, Any] = {"params": query, "headers": {"Idempotency-Key": str(uuid.uuid4())}}
        if path == "/media":
            more["files"] = {"file": ("a.txt", b"no picture", "text/plain")}
        elif body is not None:
            more["json"] = body
        answer = world.client.request(method, f"{prefix}{path}", **more)
        if answer.status_code == 401 and answer.json()["error"]["code"] == "UNAUTHORIZED":
            continue
        name = _operation(method, path)
        answered.add(name)
        if name in REFERENCE or not answer.content:
            continue
        said = answer.json()
        words = json.dumps(said, ensure_ascii=False)
        told = [secret for secret in secrets if secret in words]
        assert not told, (label, told)
        assert 37 not in [v for v in said.values() if isinstance(v, int)], label
        if name.startswith("GET"):
            seen += "فطيرة" in words
            allowed = TEASER | {"items", "total", "capped", "offers", "free", "error"}
            allowed |= {"code", "message", "details"} | {"name_ar", "name_en"}
            assert set(_keys(said)) <= allowed, label
    assert answered == PUBLIC
    assert seen >= 2, "the offer itself was shown, in the list and alone"


def test_what_needs_a_person_now(client, world: World) -> None:
    giver = world.person("ليلى")
    listing = giver.share()
    for path in (
        "/listings",
        "/listings?lat=33.5&lng=36.3",
        f"/listings?ids={listing['id']}",
        f"/listings/{listing['id']}",
        "/map?bbox=36,33,37,34&zoom=12",
        f"/providers/{listing['provider']['id']}",
    ):
        answer = client.get(f"/api/v1{path}")
        assert answer.status_code == 401, path
        refused(answer, "UNAUTHORIZED")
        ok(world.look(path))


# --- Teasers ------------------------------------------------------------------
def test_a_teaser(world: World) -> None:
    baker, layla = world.person("أحمد"), world.person("ليلى")
    shop = baker.open_shop()
    bread = baker.sell(shop["id"], title="خبز عربي", pickup_end=in_minutes(100))
    meal = layla.share(title="مجدرة", pickup_end=in_minutes(90))
    found = _offers(world)
    assert (found["total"], found["capped"]) == (2, False)
    assert [item["id"] for item in found["items"]] == [meal["id"], bread["id"]], "soonest first"
    home, sold = found["items"]
    assert set(home) == set(sold) == TEASER
    assert (sold["discount_percent"], sold["governorate"]) == (50, "SY-DI")
    governorate = GOVERNORATES["SY-DI"]
    whole = {"name_ar": governorate.name_ar, "name_en": governorate.name_en}
    # The owner's decision of 30 December 2026: a visitor learns no quarter, of nobody.
    assert home["area"] == sold["area"] == whole != shop["area"]
    alone = ok(world.client.get(f"/api/v1/public/offers/{bread['id']}"))
    assert alone == sold


def test_filters_and_counts(world: World) -> None:
    baker, layla = world.person("أحمد"), world.person("ليلى")
    shop = baker.open_shop()
    for _ in range(3):
        baker.sell(shop["id"])
    layla.share(lat=ALEPPO[0], lng=ALEPPO[1])
    assert _offers(world, governorate="SY-HL")["total"] == 1
    assert _offers(world, category="bread", limit=2)["total"] == 3
    assert len(_offers(world, category="bread", limit=2)["items"]) == 2
    assert _offers(world, offer_type="free")["total"] == 1
    assert _offers(world, governorate="SY-HI") == {"items": [], "total": 0, "capped": False}
    counts = ok(world.client.get("/api/v1/public/map"))
    assert counts["total"] == 4 and len(counts["items"]) == 14
    by_code = {item["governorate"]: (item["offers"], item["free"]) for item in counts["items"]}
    assert (by_code["SY-DI"], by_code["SY-HL"], by_code["SY-HI"]) == ((3, 0), (1, 1), (0, 0))
    for wrong in ({"limit": 25}, {"limit": 0}, {"governorate": "LB"}, {"category": "cars"}):
        answer = world.client.get("/api/v1/public/offers", params=wrong)
        refused(answer, "VALIDATION_ERROR")


def test_a_long_count_stops(world: World, monkeypatch) -> None:
    monkeypatch.setattr(teasers, "MOST", 2)
    monkeypatch.setattr(teasers, "_COUNTED", 3)
    baker = world.person("أحمد")
    shop = baker.open_shop()
    for number in range(1, 5):
        baker.sell(shop["id"])
        found = _offers(world, limit=2)
        assert (found["total"], found["capped"]) == (min(number, 3), number > 3)


def test_only_offers_that_can_be_had(world: World, travel) -> None:
    baker = world.person("أحمد")
    shop = baker.open_shop()
    gone = baker.sell(shop["id"])
    paused = baker.sell(shop["id"])
    ends = baker.sell(shop["id"], pickup_end=in_minutes(60))
    ok(baker.request("DELETE", f"/listings/{gone['id']}"), 204)
    ok(baker.request("PATCH", f"/listings/{paused['id']}", json={"status": "paused"}))
    assert [item["id"] for item in _offers(world)["items"]] == [ends["id"]]
    travel(minutes=61)
    assert _offers(world)["items"] == []
    for listing in (gone, paused, ends, {"id": uuid.uuid4()}):
        answer = world.client.get(f"/api/v1/public/offers/{listing['id']}")
        refused(answer, "NOT_FOUND")
        assert "cache-control" not in answer.headers


@pytest.mark.parametrize(
    ("typed", "shown"),
    [
        ("خبز اتصل 0944777123", "خبز اتصل"),
        ("خبز ٠٩٤٤٧٧٧١٢٣ طازة", "خبز طازة"),
        ("خبز بـ 1500 بس", "خبز بـ 1500 بس"),
        ("0944777123", "خبز ومعجنات"),
    ],
)
def test_no_phone_number_in_a_title(world: World, typed: str, shown: str) -> None:
    baker = world.person("أحمد")
    listing = baker.sell(baker.open_shop()["id"], title=typed)
    names = {c["slug"]: c["name_ar"] for c in ok(world.client.get("/api/v1/categories"))}
    [teaser] = _offers(world)["items"]
    assert teaser["title"] == (names["bread"] if typed.isdigit() else shown)
    assert listing["title"] == typed


def test_a_business_past_its_date(world: World, travel, monkeypatch) -> None:
    monkeypatch.setattr(settings, "business_verify_grace_days", 1)
    baker, layla = world.person("أحمد"), world.person("ليلى")
    shop = baker.open_shop()
    bread = baker.sell(shop["id"], pickup_end=in_minutes(6 * 24 * 60))
    path = f"/api/v1/public/offers/{bread['id']}"
    ok(world.client.get(path))
    travel(hours=25)
    meal = layla.share()
    assert [item["id"] for item in _offers(world)["items"]] == [meal["id"]]
    refused(world.client.get(path), "NOT_FOUND")
    counts = ok(world.client.get("/api/v1/public/map"))
    assert counts["total"] == 1
    ok(baker.request("PATCH", f"/providers/{shop['id']}", json={"phone": baker.phone}))
    asked = {"provider_id": shop["id"], "media_ids": [world.picture(baker)]}
    ok(baker.post("/verifications", asked), 201)
    assert _offers(world)["total"] == 2, "back while the question is open"


# --- Kept answers -------------------------------------------------------------
def test_a_cdn_may_keep_them_and_the_server_does(world: World, monkeypatch) -> None:
    now = 1000.0
    monkeypatch.setattr("app.core.kept.time.monotonic", lambda: now)
    baker = world.person("أحمد")
    shop = baker.open_shop()
    first = baker.sell(shop["id"])
    for path in ("/public/offers", "/public/map", f"/public/offers/{first['id']}"):
        answer = world.client.get(f"/api/v1{path}")
        assert answer.headers["cache-control"] == ("public, max-age=60, stale-while-revalidate=300")
        assert "set-cookie" not in answer.headers
    baker.sell(shop["id"])

    def totals() -> tuple[int, int]:
        paths = ("/api/v1/public/offers", "/api/v1/public/map")
        offers, there = (ok(world.client.get(path))["total"] for path in paths)
        return offers, there

    assert totals() == (1, 1)
    now += 61
    assert totals() == (2, 2)
