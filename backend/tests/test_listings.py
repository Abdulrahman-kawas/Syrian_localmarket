"""The table of rules for offers (section 6), and who may change one."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import pytest

from app.core import clock
from tests.conftest import requires_db
from tests.world import World, in_minutes, number_now, offer, ok, refused, sakbeh

DAYS = 24 * 60
pytestmark = requires_db


@pytest.fixture
def home(world: World):
    return world.person("ليلى")


@pytest.fixture
def shop(world: World):
    owner = world.person("عبد الرحمن")
    return owner, owner.open_shop()["id"]


def _day(offset: int) -> str:
    return (clock.today() + timedelta(days=offset)).isoformat()


# --- Homes --------------------------------------------------------------------
def test_everything_a_home_offer_shows(home) -> None:
    listing = home.share(
        quantity=4,
        feeds_people=2,
        description="بدون بهار",
        storage_note="بالبراد",
        contains=["gluten", "milk", "gluten"],
        expiry_date=_day(1),
        expiry_class="use_by",
        hold_minutes=45,
    )
    assert listing["offer_type"] == "free" and listing["status"] == "active"
    assert listing["price"] is listing["original_price"] is listing["discount_percent"] is None
    assert (listing["quantity_available"], listing["quantity_total"]) == (4, 4)
    assert listing["contains"] == ["gluten", "milk"]
    assert (listing["hold_minutes"], listing["pickup_place"]) == (45, "landmark")
    assert (listing["is_mine"], listing["auto_accept"]) == (True, False)
    assert listing["claim_block"] == {"code": "OWN_LISTING", "until": None}
    assert listing["location"]["exact"] is False and listing["address_note"] is None
    assert listing["phone"] is None and listing["images"] == []


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"quantity": 11}, "quantity"),
        ({"quantity": 0}, "quantity"),
        ({"price": "10"}, "price"),
        ({"max_per_person": 2}, "max_per_person"),
        ({"hold_minutes": 20}, "hold_minutes"),
        ({"hold_minutes": 181}, "hold_minutes"),
        ({"address_note": None}, "address_note"),
        ({"lat": None}, "lat"),
        ({"title": "م"}, "title"),
        ({"category": "phones"}, "category"),
        ({"cooked_at": None}, "cooked_at"),
        ({"feeds_people": 51}, "feeds_people"),
        ({"contains": ["poison"]}, "contains.0"),
        ({"expiry_date": "2030-01-01"}, "expiry_class"),
        ({"media_ids": [str(uuid.uuid4())]}, "media_ids"),
        ({"media_ids": [str(uuid.uuid4()) for _ in range(6)]}, "media_ids"),
        ({"address_note": "x" * 301}, "address_note"),
    ],
)
def test_home_offers_that_make_no_sense(home, changes, field) -> None:
    answer = home.post("/listings", sakbeh(**changes))
    assert refused(answer, "VALIDATION_ERROR")["field"] == field


def test_pickup_windows_of_homes(home) -> None:
    for changes, field in (
        ({"pickup_end": in_minutes(-1), "pickup_start": in_minutes(-60)}, "pickup_end"),
        ({"pickup_end": in_minutes(60), "pickup_start": in_minutes(90)}, "pickup_end"),
        ({"pickup_start": in_minutes(DAYS * 14 + 5), "pickup_end": in_minutes(DAYS * 15)}, "start"),
        ({"pickup_end": in_minutes(DAYS * 30 + 5)}, "pickup_end"),
    ):
        answer = home.post("/listings", sakbeh(category="packaged", cooked_at=None, **changes))
        assert field in refused(answer, "VALIDATION_ERROR")["field"], changes
    late = home.post("/listings", sakbeh(pickup_end=in_minutes(DAYS * 2 + 5)))
    assert refused(late, "VALIDATION_ERROR")["field"] == "pickup_end", "cooked food keeps two days"


def test_a_home_offers_a_tin_until_its_expiry_date(home) -> None:
    dates = {"pickup_start": in_minutes(DAYS), "pickup_end": in_minutes(DAYS * 12)}
    tin = {"category": "packaged", "cooked_at": None, "expiry_class": "best_before", **dates}
    refused(home.post("/listings", sakbeh(**tin, expiry_date=_day(11))), "PAST_USE_BY")
    assert home.share(**tin, expiry_date=_day(13))["expiry_date"] == _day(13)


def test_cooked_food_from_a_home_is_from_today(home, shop) -> None:
    old = home.post("/listings", sakbeh(cooked_at=in_minutes(-24 * 60 - 5)))
    assert refused(old, "VALIDATION_ERROR")["field"] == "cooked_at"
    future = home.post("/listings", sakbeh(cooked_at=in_minutes(10)))
    assert refused(future, "VALIDATION_ERROR")["field"] == "cooked_at"
    home.share(category="bread", cooked_at=None)
    owner, shop_id = shop
    owner.sell(shop_id, category="cooked")


def test_two_offers_until_the_first_handover_then_five(world: World, home) -> None:
    listings = [home.share(), home.share()]
    assert refused(home.post("/listings", sakbeh()), "LISTING_LIMIT") == {"max": 2}
    receiver = world.person()
    claim = receiver.claim(listings[0])
    ok(home.act(claim, "accept"))
    ok(home.finish(claim, "live_type", number=number_now(claim)))
    for _ in range(4):  # the handed one is sold out and no longer counts
        home.share()
    assert refused(home.post("/listings", sakbeh()), "LISTING_LIMIT") == {"max": 5}
    ok(home.request("DELETE", f"/listings/{listings[1]['id']}"), 204)
    home.share()


def test_only_in_syria(home) -> None:
    for lat, lng, code in ((33.8938, 35.5018, "LB"), (52.52, 13.405, "DE")):
        answer = home.post("/listings", sakbeh(lat=lat, lng=lng))
        details = refused(answer, "COUNTRY_NOT_SUPPORTED")
        assert details["country_code"] == code
        assert details["country_name_ar"] and details["country_name_en"]
    refused(home.post("/listings", sakbeh(lat=34.5, lng=30.0)), "COUNTRY_NOT_SUPPORTED")


# --- Prices -------------------------------------------------------------------
@pytest.mark.parametrize(
    ("price", "original", "percent"),
    [
        ("90", "100", 10),
        ("89.99", "100", 10),
        (50, 100, 50),
        ("0.01", "1000", 99),
        ("٤٠", "٨٠", 50),
    ],
)
def test_discounts(shop, price, original, percent) -> None:
    owner, shop_id = shop
    listing = owner.sell(shop_id, price=price, original_price=original)
    assert listing["discount_percent"] == percent


def test_less_than_ten_percent_is_no_discount(shop) -> None:
    owner, shop_id = shop
    for price, original in (("90.01", "100"), ("100", "100"), ("200", "100")):
        answer = owner.post("/listings", offer(shop_id, price=price, original_price=original))
        assert refused(answer, "DISCOUNT_TOO_SMALL") == {"min_percent": 10}
    for changes, field in (
        ({"price": None}, "price"),
        ({"original_price": None}, "original_price"),
        ({"price": "0"}, "price"),
        ({"price": "1.234"}, "price"),
        ({"price": "abc"}, "price"),
        ({"hold_minutes": 60}, "hold_minutes"),
        ({"quantity": 60_001}, "quantity"),
    ):
        answer = owner.post("/listings", offer(shop_id, **changes))
        assert refused(answer, "VALIDATION_ERROR")["field"] == field, changes


def test_business_offers_reach_a_month_ahead(shop) -> None:
    owner, shop_id = shop
    owner.sell(shop_id, pickup_end=in_minutes(DAYS * 30 - 5))
    late = owner.post("/listings", offer(shop_id, pickup_end=in_minutes(DAYS * 30 + 5)))
    assert refused(late, "VALIDATION_ERROR")["field"] == "pickup_end"
    free = {"offer_type": "free", "price": None, "original_price": None}
    owner.sell(shop_id, **free, quantity=500)
    too_many = owner.post("/listings", offer(shop_id, **free, quantity=501))
    assert refused(too_many, "VALIDATION_ERROR")["field"] == "quantity"


def test_a_business_offer_is_at_the_business(shop) -> None:
    owner, shop_id = shop
    listing = owner.sell(shop_id, lat=36.2, lng=37.1, address_note="elsewhere", auto_accept=False)
    assert listing["location"] == {"lat": 33.5138, "lng": 36.2765, "exact": True}
    assert (listing["pickup_place"], listing["auto_accept"]) == ("premises", True)


# --- Old food -----------------------------------------------------------------
def test_food_past_its_use_by_day_is_refused(shop) -> None:
    owner, shop_id = shop
    use_by = {"expiry_class": "use_by"}
    gone = owner.post("/listings", offer(shop_id, expiry_date=_day(-1), **use_by))
    refused(gone, "PAST_USE_BY")
    beyond = offer(shop_id, expiry_date=_day(1), pickup_end=in_minutes(3 * 24 * 60), **use_by)
    refused(owner.post("/listings", beyond), "PAST_USE_BY")
    owner.sell(shop_id, expiry_date=_day(2), pickup_end=in_minutes(24 * 60), **use_by)


def test_whatever_is_past_its_date_is_not_for_people(shop) -> None:
    owner, shop_id = shop
    over = {"expiry_date": _day(-1), "expiry_class": "best_before"}
    refused(owner.post("/listings", offer(shop_id, **over)), "PAST_USE_BY")
    last = {"expiry_date": _day(3), "expiry_class": "best_before"}
    refused(
        owner.post("/listings", offer(shop_id, pickup_end=in_minutes(DAYS * 5), **last)),
        "PAST_USE_BY",
    )
    assert owner.sell(shop_id, **last)["expiry_date"] == _day(3)


def test_an_edit_cannot_stretch_the_window_past_use_by(shop) -> None:
    owner, shop_id = shop
    listing = owner.sell(
        shop_id, expiry_date=_day(1), expiry_class="use_by", pickup_end=in_minutes(120)
    )
    later = {"pickup_end": in_minutes(3 * 24 * 60)}
    refused(owner.request("PATCH", f"/listings/{listing['id']}", json=later), "PAST_USE_BY")


# --- Changing -----------------------------------------------------------------
def _patch(person, listing, **changes: Any) -> Any:
    return person.request("PATCH", f"/listings/{listing['id']}", json=changes)


def test_edit_an_offer_nobody_asked_for(shop) -> None:
    owner, shop_id = shop
    listing = owner.sell(shop_id, description="طازج")
    changed = ok(_patch(owner, listing, title="كعك", price="20", quantity=7, description=None))
    assert (changed["title"], changed["price"], changed["discount_percent"]) == ("كعك", "20.00", 80)
    assert changed["quantity_total"] == 7 and changed["description"] is None
    assert refused(_patch(owner, listing, price="95"), "DISCOUNT_TOO_SMALL")
    assert refused(_patch(owner, listing, title=None), "VALIDATION_ERROR")["field"] == "title"
    assert (
        ok(_patch(owner, listing, offer_type="free", provider_id=str(uuid.uuid4())))["offer_type"]
        == "sale"
    ), "these two never change"


def test_with_open_claims_only_harmless_changes(world: World, shop) -> None:
    owner, shop_id = shop
    listing = owner.sell(shop_id, pickup_end=in_minutes(200))
    world.person().claim(listing, 3)
    ok(_patch(owner, listing, description="جديد", storage_note="بارد", pickup_end=in_minutes(400)))
    for changes in ({"price": "10"}, {"title": "غيره"}, {"pickup_end": in_minutes(60)}):
        assert refused(_patch(owner, listing, **changes), "HAS_LIVE_CLAIMS") == {"count": 1}
    ok(_patch(owner, listing, title=listing["title"], description="نفس الاسم"))
    paused = ok(_patch(owner, listing, status="paused"))
    assert paused["status"] == "paused"
    assert ok(_patch(owner, listing, status="active"))["status"] == "active"


def test_stock_never_falls_below_what_is_promised(world: World, shop) -> None:
    owner, shop_id = shop
    listing = owner.sell(shop_id, quantity=10)
    world.person().claim(listing, 4)

    def stock(available: int) -> Any:
        return owner.request(
            "PUT", f"/listings/{listing['id']}/stock", json={"quantity_available": available}
        )

    empty = ok(stock(0))
    assert (empty["quantity_available"], empty["quantity_total"]) == (0, 4)
    assert empty["status"] == "reserved"
    more = ok(stock(20))
    assert (more["quantity_available"], more["quantity_total"], more["status"]) == (
        20,
        24,
        "active",
    )
    refused(stock(-1), "VALIDATION_ERROR")
    refused(stock(60_000), "VALIDATION_ERROR")


def test_nobody_else_can_touch_an_offer(world: World, home, shop) -> None:
    owner, shop_id = shop
    listing, mine = home.share(), owner.sell(shop_id)
    rival = world.person("منافس")
    rival_shop = rival.open_shop(name="منافس")["id"]
    path = f"/listings/{mine['id']}"
    refused(_patch(rival, mine, title="مسروق"), "FORBIDDEN")
    refused(rival.request("PUT", path + "/stock", json={"quantity_available": 0}), "FORBIDDEN")
    refused(rival.request("DELETE", path), "FORBIDDEN")
    refused(_patch(owner, listing, title="مسروق"), "FORBIDDEN")
    refused(rival.post("/listings", offer(shop_id)), "FORBIDDEN")
    refused(rival.post("/listings", offer(str(uuid.uuid4()))), "NOT_FOUND")
    refused(rival.request("GET", f"/listings/mine?provider_id={shop_id}"), "FORBIDDEN")
    assert rival.get("/listings/mine")["items"] == []
    assert owner.get(path)["title"] == "خبز عربي"
    rival.sell(rival_shop)


def test_mine_live_and_past(world: World, shop, travel) -> None:
    owner, shop_id = shop
    short = owner.sell(shop_id, pickup_end=in_minutes(30))
    long = owner.sell(shop_id, pickup_end=in_minutes(500))
    dropped = owner.sell(shop_id)
    own = owner.share()
    ok(owner.request("DELETE", f"/listings/{dropped['id']}"), 204)
    travel(minutes=31)
    live = owner.get("/listings/mine")["items"]
    assert [i["id"] for i in live] == [own["id"], long["id"]]
    past = owner.get("/listings/mine", state="past")["items"]
    assert [(i["id"], i["status"]) for i in past] == [
        (dropped["id"], "withdrawn"),
        (short["id"], "expired"),
    ]
    assert [i["id"] for i in owner.get("/listings/mine", provider_id=shop_id)["items"]] == [
        long["id"]
    ]


def test_withdrawn_offers_are_gone_for_strangers_only(world: World, shop) -> None:
    owner, shop_id = shop
    listing = owner.sell(shop_id)
    customer = world.person()
    claim = customer.claim(listing)
    ok(owner.request("DELETE", f"/listings/{listing['id']}?cancel_claims=true"), 204)
    path = f"/listings/{listing['id']}"
    refused(world.look(path), "NOT_FOUND")
    for person in (owner, customer, world.admin()):
        assert person.get(path)["status"] == "withdrawn"
    seen = customer.get(path)["my_claim"]
    assert seen == {"id": claim["id"], "state": "cancelled"}
    refused(_patch(owner, listing, title="رجع"), "NOT_FOUND")


def test_the_same_form_sent_twice_is_one_offer(home) -> None:
    key, body = str(uuid.uuid4()), sakbeh()
    first = ok(home.post("/listings", body, key=key), 201)
    assert ok(home.post("/listings", body, key=key), 201)["id"] == first["id"]
    assert len(home.get("/listings/mine")["items"]) == 1
    refused(home.request("POST", "/listings", json=body), "BAD_REQUEST")


def test_reporting_an_offer(world: World, home) -> None:
    listing, reader = home.share(), world.person()
    path = f"/listings/{listing['id']}/report"
    ok(reader.post(path, {"kind": "not_food", "note": "هاد مو أكل"}), 201)
    refused(reader.post(path, {"kind": "ill"}), "VALIDATION_ERROR")
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert [(r["kind"], r["note"]) for r in trace["reports"]] == [("not_food", "هاد مو أكل")]
    assert trace["events"][-1]["event"] == "reported" and trace["chain_valid"]


def test_unknown_things_are_not_found(home) -> None:
    refused(home.request("GET", f"/listings/{uuid.uuid4()}"), "NOT_FOUND")
    refused(home.request("GET", "/listings/not-a-uuid"), "VALIDATION_ERROR")
