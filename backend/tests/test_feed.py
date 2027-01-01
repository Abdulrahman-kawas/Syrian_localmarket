"""The feed, compared with a plain sort over 3,000 random offers."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import text

from app.core import clock
from app.db.session import engine
from app.geo import distance_km
from app.services import feed
from tests.conftest import requires_db
from tests.world import ALEPPO, DAMASCUS, World, in_minutes, ok, refused

pytestmark = requires_db

HERE: dict[str, Any] = {"lat": 33.5138, "lng": 36.2765}


@pytest.fixture
def crowd(clean_tables, client) -> list[Any]:
    from loadtest.seed import fill

    fill(engine, 3000)
    with engine.begin() as connection:
        # Some of everything that must never be shown.
        for status, share in (("paused", 3), ("frozen", 5), ("hidden", 7), ("sold_out", 11)):
            connection.execute(
                text(
                    "UPDATE listings SET status = :s, qty_reserved = 0,"
                    " qty_handed = CASE WHEN :s = 'sold_out' THEN qty_total ELSE 0 END"
                    f" WHERE status = 'active' AND tile_x % 13 = {share}"
                ),
                {"s": status},
            )
        connection.execute(
            text(
                "UPDATE listings SET pickup_start = pickup_start - interval '1 day',"
                " pickup_end = now() - interval '1 min' WHERE status = 'active' AND tile_y % 17 = 1"
            )
        )
        return list(
            connection.execute(
                text("SELECT * FROM listings WHERE status = 'active' AND pickup_end > now()")
            ).all()
        )


def _pages(world, limit: int = 50, **params: Any) -> list[dict[str, Any]]:
    """Follow the cursor to the end."""
    items: list[dict[str, Any]] = []
    cursor = None
    for _ in range(200):
        page = ok(world.look("/listings", params={**params, "limit": limit, "cursor": cursor}))
        items += page["items"]
        assert page["has_more"] == (page["next_cursor"] is not None)
        cursor = page["next_cursor"]
        if not cursor:
            return items
    raise AssertionError("the pages never end")


def _km(row: Any) -> float:
    return distance_km(HERE["lat"], HERE["lng"], row.public_lat, row.public_lng)


def test_nearest_returns_every_offer_once_in_order(world, crowd) -> None:
    items = _pages(world, **HERE)
    assert len(items) == len(crowd) and {i["id"] for i in items} == {str(r.id) for r in crowd}
    by_id = {str(r.id): r for r in crowd}
    kilometres = [_km(by_id[i["id"]]) for i in items]
    # Offers are moved by up to 0.7 m for paging, so neighbours may swap within 2 m.
    assert all(b - a > -0.002 for a, b in zip(kilometres, kilometres[1:], strict=False))
    assert [i["within_radius"] for i in items] == [km <= 10 for km in kilometres]


@pytest.mark.parametrize("limit", [1, 7, 20])
def test_page_size_does_not_change_the_order(world, crowd, limit: int) -> None:
    whole = [i["id"] for i in ok(world.look("/listings", params={**HERE, "limit": 50}))["items"]]
    pages: list[str] = []
    cursor = None
    while len(pages) < 40:
        page = ok(world.look("/listings", params={**HERE, "limit": limit, "cursor": cursor}))
        pages += [i["id"] for i in page["items"]]
        cursor = page["next_cursor"]
    assert pages[:40] == whole[:40]


@pytest.mark.parametrize(
    ("params", "keep"),
    [
        ({"offer_type": "free"}, lambda r: r.offer_type == "free"),
        ({"category": "cooked"}, lambda r: r.category == "cooked"),
        ({"provider_kind": "bakery"}, lambda r: r.provider_kind == "bakery"),
        ({"governorate": "SY-HL"}, lambda r: r.governorate == "SY-HL"),
        ({"max_price": "100"}, lambda r: r.price is None or r.price <= 100),
        ({"q": "لبنه"}, lambda r: "لبنة" in r.title),
        (
            {"q": "فروج", "governorate": "SY-HI", "offer_type": "sale"},
            lambda r: "فروج" in r.title and r.governorate == "SY-HI" and r.offer_type == "sale",
        ),
    ],
)
@pytest.mark.parametrize("sort", ["nearest", "discount"])
def test_filters_with_a_position(world, crowd, params, keep, sort) -> None:
    wanted = {str(r.id) for r in crowd if keep(r)}
    assert wanted, "the data must contain a match"
    found = [i["id"] for i in _pages(world, sort=sort, **HERE, **params)]
    assert len(found) == len(set(found))
    if len(wanted) <= 1000 or sort == "nearest":
        assert set(found) == wanted
    else:
        assert len(found) == 1000


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"category": "fish"},
        {"category": "fish", "offer_type": "free"},
        {"category": "fish", "governorate": "SY-HL"},
        {"provider_kind": "warehouse"},
        {"q": "فروج"},
    ],
)
def test_nothing_is_lost_when_a_walk_is_cut_short(world, crowd, monkeypatch, params) -> None:
    """Rare offers lie beyond what one request looks at; the cursor goes on from there."""
    monkeypatch.setattr(feed, "_LOOKS", (20, 60))
    wanted = {
        str(r.id)
        for r in crowd
        if all(getattr(r, name) == value for name, value in params.items() if name != "q")
        and ("q" not in params or params["q"] in r.title)
    }
    assert wanted, "the data must contain a match"
    found = [i["id"] for i in _pages(world, **HERE, **params)]
    assert len(found) == len(set(found)) and set(found) == wanted


def test_rare_food_is_on_the_first_page(world: World, monkeypatch) -> None:
    monkeypatch.setattr(feed, "_LOOKS", (2, 4))
    for step in range(6):
        near = {"lat": 33.51 + step / 1000, "lng": 36.29}
        world.person().share(title="بندورة", category="vegetables", cooked_at=None, **near)
    lat, lng = ALEPPO
    far = world.person().share(title="مجدرة", lat=lat, lng=lng)
    page = world.person("ليلى").get("/listings", **HERE, category="cooked")
    assert [i["id"] for i in page["items"]] == [far["id"]]


@pytest.mark.parametrize(
    ("sort", "column", "down"),
    [
        ("ending_soon", "pickup_end", False),
        ("newest", "created_at", True),
    ],
)
def test_sorts_by_time_within_a_governorate(world, crowd, sort, column, down) -> None:
    mine = [r for r in crowd if r.governorate == "SY-HL"]
    mine.sort(key=lambda r: (getattr(r, column), r.id), reverse=down)
    expected = [str(r.id) for r in mine]
    assert [i["id"] for i in _pages(world, sort=sort, governorate="SY-HL")] == expected
    aleppo: dict[str, Any] = {"lat": ALEPPO[0], "lng": ALEPPO[1]}
    assert [i["id"] for i in _pages(world, sort=sort, **aleppo)] == expected


def test_without_a_position_it_is_damascus_ending_soon(world, crowd) -> None:
    answer = ok(world.look("/listings"))
    assert {i["governorate"] for i in answer["items"]} == {"SY-DI"}
    ends = [i["pickup_end"] for i in answer["items"]]
    assert ends == sorted(ends) and answer["summary"] is None
    assert answer["items"][0]["distance_m"] is None
    assert answer["items"][0]["within_radius"] is None


def test_discount_puts_free_food_first_then_the_best_price(world, crowd) -> None:
    items = _pages(world, sort="discount", **HERE)
    percents = [100 if i["offer_type"] == "free" else i["discount_percent"] for i in items]
    assert percents == sorted(percents, reverse=True) and len(items) == 1000


def test_all_of_syria_in_order(world, crowd) -> None:
    for sort, column, down in (
        ("ending_soon", "pickup_end", False),
        ("newest", "created_at", True),
    ):
        every = sorted(((getattr(r, column), r.id) for r in crowd), reverse=down)
        found = _pages(world, sort=sort, everywhere=True)
        assert [i["id"] for i in found] == [str(key) for _, key in every]
    assert len({i["governorate"] for i in found}) == 14
    sweets = _pages(world, everywhere=True, category="sweets")
    assert len(sweets) == len([r for r in crowd if r.category == "sweets"]) > 0


def test_the_best_price_without_a_position(world, crowd) -> None:
    def best(rows: list[Any]) -> list[str]:
        pool = sorted(rows, key=lambda r: (r.pickup_end, r.id))[:1000]
        rank = {r.id: -(100 if r.discount_percent is None else r.discount_percent) for r in pool}
        pool.sort(key=lambda r: (rank[r.id], r.pickup_end, r.id))
        return [str(r.id) for r in pool]

    here = [r for r in crowd if r.governorate == "SY-HL"]
    found = _pages(world, sort="discount", governorate="SY-HL")
    assert [i["id"] for i in found] == best(here)
    found = _pages(world, sort="discount", everywhere=True)
    assert [i["id"] for i in found] == best(crowd)


def test_summary_counts_what_is_within_the_radius(world, crowd) -> None:
    near = sorted((r for r in crowd if _km(r) <= 3), key=_km)
    summary = ok(world.look("/listings", params={**HERE, "radius_km": 3}))["summary"]
    soon = [r for r in near[:100] if (r.pickup_end - clock.utcnow()).total_seconds() < 7200]
    assert summary == {
        "count": min(100, len(near)),
        "capped": len(near) >= 100,
        "closing_soon": len(soon),
    }
    few = ok(world.look("/listings", params={**HERE, "radius_km": 0.5, "sort": "newest"}))
    assert few["summary"]["count"] == len([r for r in crowd if _km(r) <= 0.5])
    second = ok(
        world.look("/listings", params={**HERE, "cursor": few["next_cursor"], "sort": "newest"})
    )
    assert second["summary"] is None


# --- Questions a feed must refuse or survive ----------------------------------
@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"lat": 33.5}, "lng"),
        ({"lng": 36.2}, "lat"),
        ({"sort": "nearest"}, "sort"),
        ({"sort": "nearest"}, "sort"),
        ({"radius_km": 200, **HERE}, "radius_km"),
        ({"q": "a"}, "q"),
        ({"cursor": "nonsense", **HERE}, "cursor"),
        ({"ids": "1,2"}, "ids"),
        ({"ids": ",".join(str(uuid.uuid4()) for _ in range(51))}, "ids"),
        ({"category": "phones"}, "category"),
        ({"limit": 51}, "limit"),
        ({"max_price": "-1"}, "max_price"),
    ],
)
def test_bad_questions(world: World, params, field) -> None:
    answer = world.look("/listings", params=params)
    assert refused(answer, "VALIDATION_ERROR")["field"] == field


@pytest.mark.parametrize("q", ["()", "' OR 1=1 --", "a:* & !b", "؟؟؟", "\\'", "%%", "<b>"])
def test_odd_searches_are_harmless(world: World, q: str) -> None:
    world.person("ليلى").share()
    for extra in ({}, {"lat": DAMASCUS[0], "lng": DAMASCUS[1]}):
        assert ok(world.look("/listings", params={"q": q, **extra}))["items"] == []


# --- Words --------------------------------------------------------------------
@pytest.mark.parametrize("typed", ["أرز", "ارز", "رُز", "رز", "الرز", "الأرز", "ارزّ"])
def test_rice_is_found_however_it_is_spelled(world: World, typed: str) -> None:
    giver = world.person("ليلى")
    giver.share(title="رز بفول")
    world.person("ريم").share(title="أرز بحليب")
    world.person("هدى").share(title="شوربة عدس")
    found = ok(world.look("/listings", params={"q": typed}))["items"]
    assert {i["title"] for i in found} == {"رز بفول", "أرز بحليب"}


def test_tomatoes_have_two_names(world: World) -> None:
    world.person("ليلى").share(title="بندورة بلدية")
    found = ok(world.look("/listings", params={"q": "طماطم"}))["items"]
    assert len(found) == 1


def test_search_finds_the_shop_name_and_beginnings_of_words(world: World) -> None:
    owner = world.person("عبد الرحمن")
    owner.sell(owner.open_shop(name="فرن الياسمين")["id"], title="كعك")
    for typed in ("ياسمين", "الياس", "فرن كعك"):
        found = ok(world.look("/listings", params={"q": typed}))["items"]
        assert [i["title"] for i in found] == ["كعك"], typed
    assert not ok(world.look("/listings", params={"q": "فرن بقلاوة"}))["items"]


# --- Particular offers --------------------------------------------------------
def test_ids_keep_their_order_and_show_ended_offers(world: World, travel) -> None:
    giver = world.person("ليلى")
    first = giver.share(pickup_end=in_minutes(10))
    second = world.person("ريم").share(pickup_end=in_minutes(500))
    gone = world.person("هدى").share()
    ok(world.client.get("/api/v1/health/live"))
    travel(minutes=20)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE listings SET status = 'withdrawn' WHERE id = :i"), {"i": gone["id"]}
        )
    asked = [second["id"], str(uuid.uuid4()), first["id"], gone["id"]]
    params = {"ids": ",".join(asked), "category": "fish"}
    items = ok(world.look("/listings", params=params))["items"]
    assert [(i["id"], i["status"]) for i in items] == [
        (second["id"], "active"),
        (first["id"], "expired"),
    ]


def test_offers_of_one_shop_whatever_its_governorate(world: World) -> None:
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop(lat=ALEPPO[0], lng=ALEPPO[1])
    mine = [owner.sell(shop["id"])["id"] for _ in range(3)]
    world.person("ليلى").share()
    for extra in ({}, HERE):
        items = ok(world.look("/listings", params={"provider_id": shop["id"], **extra}))["items"]
        assert {i["id"] for i in items} == set(mine)


def test_what_a_card_says(world: World) -> None:
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop(name="فرن الحي")
    owner.sell(
        shop["id"],
        price="47.90",
        original_price="100",
        unit_label="ربطة",
        expiry_date="2030-01-05",
        expiry_class="best_before",
    )
    params = {"lat": 33.5228, "lng": 36.2765}
    card = ok(world.look("/listings", params=params))["items"][0]
    assert card["provider"] == {
        "id": shop["id"],
        "name": "فرن الحي",
        "kind": "bakery",
        "verified": False,
        "deals": 0,
    }
    assert (card["price"], card["original_price"], card["discount_percent"]) == (
        "47.90",
        "100.00",
        52,
    )
    assert (card["distance_m"], card["location_exact"]) == (1000, True)
    assert (card["currency"], card["unit_label"]) == ("SYP", "ربطة")
    assert (card["expiry_date"], card["expiry_class"]) == ("2030-01-05", "best_before")
    assert card["area"]["name_ar"] and card["within_radius"] is True


# --- People who do not want to meet -------------------------------------------
def test_blocks_hide_offers_both_ways(world: World) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    offer = giver.share()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO blocks (id, blocker_id, blocked_id, created_at)"
                " VALUES (gen_random_uuid(), :a, :b, now())"
            ),
            {"a": giver.id, "b": receiver.id},
        )
    back = receiver.share()
    assert [i["id"] for i in receiver.get("/listings", **HERE)["items"]] == [back["id"]]
    assert [i["id"] for i in giver.get("/listings", **HERE)["items"]] == [offer["id"]]
    refused(giver.post("/claims", {"listing_id": back["id"]}), "BLOCKED")
    assert len(world.person("ريم").get("/listings", **HERE)["items"]) == 2
