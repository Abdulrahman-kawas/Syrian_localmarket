"""Paid for somebody else (contract, section 23)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import pytest

from app.core import clock
from app.core.config import settings
from app.core.text import is_card_number
from app.db.session import SessionLocal
from app.models import Listing, PaidForward
from app.worker import sweep
from tests.conftest import requires_db
from tests.world import Person, World, in_minutes, ok, refused

pytestmark = requires_db

SHAM = {"service": "sham_cash", "label": None, "account": "9f2c-4471-aa30", "holder": "فرن الحي"}
BANK = {"service": "bank", "label": "المصرف التجاري", "account": "0102 3344 55", "holder": "أحمد"}
YOGHURT = {"title": "لبن كيلو", "category": "dairy_eggs", "quantity": 4}


@pytest.fixture
def scene(world: World, monkeypatch) -> tuple[Person, Person, str]:
    """Somebody who wants to pay, a baker, and the baker's verified shop."""
    monkeypatch.setattr(settings, "free_cooldown_hours", 0)
    payer, baker = world.person("هدى"), world.person("أحمد")
    shop = baker.open_shop()["id"]
    world.approve(baker, shop)
    change = {"pay_to": [SHAM, BANK]}
    saved = ok(baker.request("PATCH", f"/providers/{shop}", json=change))
    assert saved["pay_to"] == [SHAM, BANK]
    assert saved["trust"]["verified"], "how to pay is not what was checked"
    return payer, baker, shop


def _do(person: Person, paid: dict[str, Any], action: str, body: Any = None) -> Any:
    return person.post(f"/paid/{paid['id']}/{action}", body)


def _told(person: Person, kind: str) -> list[str]:
    notices = person.get("/users/me/notices")["items"]
    return [one["data"]["state"] for one in notices if one["type"] == kind]


def _later(monkeypatch, **amount: float) -> None:
    now = clock.utcnow() + timedelta(**amount)
    monkeypatch.setattr(clock, "utcnow", lambda: now)


# --- From an offer ------------------------------------------------------------
def test_from_an_offer_to_the_hand_of_somebody_else(world: World, scene) -> None:
    payer, baker, shop = scene
    picture = world.picture(baker)
    bread = baker.sell(
        shop, media_ids=[picture], description="ربطة من فرن الحطب", contains=["gluten"]
    )
    paid = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 5}), 201)
    assert (paid["state"], paid["amount"], paid["side"]) == ("agreed", "250.00", "payer")
    assert paid["pay_to"] == [SHAM, BANK]
    assert paid["payer_name"] is None and paid["gift"] is None
    assert _told(baker, "paid_shop") == ["agreed"]

    paid = ok(_do(payer, paid, "sent", {"way": "sham_cash", "reference": "TX 991"}))
    assert (paid["state"], paid["due_at"]) == ("sent", None)
    (at_shop,) = baker.get("/paid", side="shop")["items"]
    assert (at_shop["payer_name"], at_shop["sent_way"], at_shop["sent_ref"]) == (
        "هدى",
        "sham_cash",
        "TX 991",
    )
    assert at_shop["pay_to"] is None and not at_shop["needs_dates"]

    # Nothing to fill in: the dates, the picture and the words are those of the offer.
    done = ok(_do(baker, paid, "received", {}))
    assert (done["state"], done["taken"], done["gift"]["status"]) == ("received", 0, "active")
    gift = world.look(f"/listings/{done['gift']['id']}").json()
    assert gift["paid_forward"] and gift["offer_type"] == "free" and gift["price"] is None
    assert gift["quantity_available"] == 5
    for same in ("title", "category", "description", "contains", "pickup_end", "expiry_date"):
        assert gift[same] == bread[same], same
    assert [one["id"] for one in gift["images"]] == [picture]
    assert baker.get(f"/listings/{bread['id']}")["quantity_available"] == 15, "sold, in a way"

    # Anybody takes one, like every free offer. Who paid is nowhere to be read.
    taker = world.person("سامر")
    world.deal(baker, gift, taker)
    assert "هدى" not in str(world.look(f"/listings/{gift['id']}").json())
    mine = payer.get(f"/paid/{paid['id']}")
    assert mine["taken"] == 1 and "سامر" not in str(mine)
    assert mine["pay_to"] is None, "only until the money has arrived"
    assert _told(payer, "paid_payer") == ["received"]
    assert _told(baker, "paid_shop") == ["sent", "agreed"]


def test_by_hand_needs_no_step_of_the_payer(scene) -> None:
    payer, baker, shop = scene
    bread = baker.sell(shop)
    paid = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 1}), 201)
    assert ok(_do(baker, paid, "received", {}))["state"] == "received"


def test_the_last_ones_of_an_offer_are_sold_out_afterwards(scene) -> None:
    payer, baker, shop = scene
    bread = baker.sell(shop, quantity=3)
    asked = {"listing_id": bread["id"], "quantity": 4}
    assert refused(payer.post("/paid", asked), "NOT_ENOUGH_LEFT") == {"available": 3}
    paid = ok(payer.post("/paid", {**asked, "quantity": 3}), 201)
    ok(_do(baker, paid, "received", {}))
    assert baker.get(f"/listings/{bread['id']}")["status"] == "sold_out"


# --- Anything else ------------------------------------------------------------
def test_anything_the_shop_has(world: World, scene) -> None:
    payer, baker, shop = scene
    asked = {**YOGHURT, "provider_id": shop, "note": "لعيلة بالحارة"}
    paid = ok(payer.post("/paid", asked), 201)
    assert (paid["state"], paid["amount"], paid["pay_to"]) == ("asked", None, None)
    refused(_do(payer, paid, "sent", {"way": "hand"}), "INVALID_STATE")
    refused(_do(baker, paid, "price", {"amount": "0"}), "VALIDATION_ERROR")
    priced = ok(_do(baker, paid, "price", {"amount": "٤٨٠"}))
    assert (priced["state"], priced["amount"]) == ("agreed", "480.00")
    assert priced["needs_dates"] and priced["note"] == "لعيلة بالحارة"
    refused(_do(baker, paid, "price", {"amount": "900"}), "INVALID_STATE")
    assert payer.get(f"/paid/{paid['id']}")["pay_to"] == [SHAM, BANK]
    ok(_do(payer, paid, "sent", {"way": "bank"}))

    assert refused(_do(baker, paid, "received", {}), "VALIDATION_ERROR")["field"] == "pickup_end"
    past = {"expiry_date": str(clock.today()), "expiry_class": "use_by"}
    dates = {"pickup_end": in_minutes(60 * 24 * 3)}
    refused(_do(baker, paid, "received", {**dates, **past}), "PAST_USE_BY")
    done = ok(_do(baker, paid, "received", {**dates, "storage_note": "بالبراد"}))
    gift = world.look(f"/listings/{done['gift']['id']}").json()
    assert (gift["title"], gift["category"], gift["storage_note"]) == (
        "لبن كيلو",
        "dairy_eggs",
        "بالبراد",
    )
    assert gift["quantity_total"] == 4
    assert _told(payer, "paid_payer") == ["received", "agreed"]


def test_what_did_not_arrive(scene) -> None:
    payer, baker, shop = scene
    bread = baker.sell(shop)
    paid = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 2}), 201)
    ok(_do(payer, paid, "sent", {"way": "bank", "reference": "55"}))
    refused(_do(payer, paid, "close"), "INVALID_STATE")  # the shop has to look first
    back = ok(_do(baker, paid, "missing"))
    assert back["state"] == "agreed" and back["due_at"]
    assert _told(payer, "paid_payer") == ["missing"]
    ok(_do(payer, paid, "sent", {"way": "sham_cash"}))
    assert ok(_do(baker, paid, "received", {}))["state"] == "received"


# --- Not this time ------------------------------------------------------------
def test_either_side_may_say_no_before_money_moves(scene) -> None:
    payer, baker, shop = scene
    asked = {**YOGHURT, "provider_id": shop}
    first = ok(payer.post("/paid", asked), 201)
    closed = ok(_do(payer, first, "close"))
    assert (closed["state"], closed["end_reason"]) == ("closed", "cancelled")
    second = ok(payer.post("/paid", asked), 201)
    assert ok(_do(baker, second, "close"))["end_reason"] == "declined"
    for paid in (first, second):
        refused(_do(baker, paid, "received", {"pickup_end": in_minutes(60)}), "INVALID_STATE")
    assert _told(payer, "paid_payer") == ["declined"]
    assert _told(baker, "paid_shop") == ["asked", "cancelled", "asked"]


def test_the_shop_gives_the_money_back(world: World, scene) -> None:
    payer, baker, shop = scene
    bread = baker.sell(shop)
    paid = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 3}), 201)
    done = ok(_do(baker, paid, "received", {}))
    gift = done["gift"]
    world.deal(baker, gift, world.person("سامر"))
    waiting = world.person("رنا").claim(gift)
    assert refused(_do(baker, paid, "close"), "HAS_LIVE_CLAIMS") == {"count": 1}
    ok(baker.act(waiting, "cancel", {"reason": "خلص الخبز"}))
    end = ok(_do(baker, paid, "close"))
    assert (end["state"], end["end_reason"], end["taken"]) == ("closed", "returned", 1)
    assert end["gift"]["status"] == "withdrawn"
    assert world.look(f"/listings/{gift['id']}").status_code == 404
    assert _told(payer, "paid_payer") == ["returned", "received"]


def test_once_all_is_taken_nothing_can_be_returned(world: World, scene) -> None:
    payer, baker, shop = scene
    paid = ok(payer.post("/paid", {"listing_id": baker.sell(shop)["id"], "quantity": 1}), 201)
    done = ok(_do(baker, paid, "received", {}))
    world.deal(baker, done["gift"], world.person("سامر"))
    refused(_do(baker, paid, "close"), "INVALID_STATE")


# --- The shop owes the portions -----------------------------------------------
def test_paid_portions_cannot_be_taken_away(world: World, scene) -> None:
    payer, baker, shop = scene
    paid = ok(payer.post("/paid", {"listing_id": baker.sell(shop)["id"], "quantity": 2}), 201)
    path = f"/listings/{ok(_do(baker, paid, 'received', {}))['gift']['id']}"
    refused(baker.request("DELETE", path), "PAID_PORTIONS")
    refused(baker.request("PUT", f"{path}/stock", json={"quantity_available": 1}), "PAID_PORTIONS")
    for change in ({"quantity": 1}, {"pickup_end": in_minutes(5)}, {"title": "غيره"}):
        refused(baker.request("PATCH", path, json=change), "PAID_PORTIONS")
    # A better picture or a word about it may come later, and the shop may close for an hour.
    assert ok(baker.request("PATCH", path, json={"description": "سخن"}))["description"] == "سخن"
    assert ok(baker.request("PATCH", path, json={"status": "paused"}))["status"] == "paused"
    assert ok(baker.request("PATCH", path, json={"status": "active"}))["status"] == "active"


def test_what_is_left_goes_up_again(world: World, scene, monkeypatch) -> None:
    payer, baker, shop = scene
    paid = ok(payer.post("/paid", {"listing_id": baker.sell(shop)["id"], "quantity": 3}), 201)
    done = ok(_do(baker, paid, "received", {}))
    world.deal(baker, done["gift"], world.person("سامر"))
    dates = {"pickup_end": in_minutes(60 * 48)}
    refused(_do(baker, paid, "again", dates), "INVALID_STATE")  # it is still up
    _later(monkeypatch, hours=6)
    from app.services import paid as service

    with SessionLocal() as db:
        assert service.remind(db) == 1
        assert service.remind(db) == 0, "once is enough"
    assert _told(baker, "paid_shop")[0] == "left"
    refused(_do(baker, paid, "again", {}), "VALIDATION_ERROR")
    more = ok(_do(baker, paid, "again", dates))
    assert more["gift"]["id"] != done["gift"]["id"] and more["taken"] == 1
    gift = world.look(f"/listings/{more['gift']['id']}").json()
    assert gift["quantity_available"] == 2 and gift["paid_forward"]
    world.deal(baker, gift, world.person("رنا"))
    assert payer.get(f"/paid/{paid['id']}")["taken"] == 2


def test_an_unsafe_offer_is_not_given_away(world: World, scene) -> None:
    payer, baker, shop = scene
    bread = baker.sell(shop)
    paid = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 1}), 201)
    with SessionLocal() as db:
        db.get_one(Listing, uuid.UUID(bread["id"])).status = "frozen"
        db.commit()
    assert refused(_do(baker, paid, "received", {}), "LISTING_CLOSED") == {"status": "frozen"}


# --- Who may ------------------------------------------------------------------
def test_only_verified_shops(world: World, scene) -> None:
    payer = scene[0]
    other = world.person("بلال")
    new = other.open_shop(name="جديد")["id"]
    home = other.share()
    refused(payer.post("/paid", {**YOGHURT, "provider_id": new}), "SHOP_NOT_VERIFIED")
    sold = other.sell(new)
    refused(payer.post("/paid", {"listing_id": sold["id"], "quantity": 1}), "SHOP_NOT_VERIFIED")
    for body in (
        {"listing_id": home["id"], "quantity": 1},  # free already
        {"provider_id": new, "quantity": 1},  # what?
        {"listing_id": sold["id"], "title": "غيره", "quantity": 1},
        {"listing_id": sold["id"], "quantity": 101},
    ):
        refused(payer.post("/paid", body), "VALIDATION_ERROR")
    home_id = home["provider"]["id"]
    refused(payer.post("/paid", {**YOGHURT, "provider_id": home_id}), "SHOP_NOT_VERIFIED")


def test_strangers_see_nothing_and_sides_do_not_mix(world: World, scene) -> None:
    payer, baker, shop = scene
    refused(baker.post("/paid", {**YOGHURT, "provider_id": shop}), "OWN_LISTING")
    paid = ok(payer.post("/paid", {"listing_id": baker.sell(shop)["id"], "quantity": 1}), 201)
    stranger = world.person("غريب")
    for method, rest, body in (
        ("GET", "", None),
        ("POST", "/received", {}),
        ("POST", "/sent", {"way": "hand"}),
        ("POST", "/close", None),
    ):
        path = f"/paid/{paid['id']}{rest}"
        refused(stranger.request(method, path, json=body), "NOT_FOUND")
    refused(stranger.request("GET", f"/paid?side=shop&provider_id={shop}"), "FORBIDDEN")
    assert stranger.get("/paid", side="shop")["items"] == []
    refused(_do(payer, paid, "received", {}), "FORBIDDEN")
    refused(_do(baker, paid, "sent", {"way": "hand"}), "FORBIDDEN")
    # Accounts are for whoever pays, not for everybody who looks at the shop.
    assert payer.get(f"/providers/{shop}")["pay_to"] is None
    assert stranger.get(f"/providers/{shop}")["pay_to"] is None


def test_staff_confirm_but_only_the_owner_says_where_money_goes(world: World, scene) -> None:
    payer, baker, shop = scene
    helper = world.person("مساعد")
    ok(baker.post(f"/providers/{shop}/members", {"email": helper.email}), 201)
    change = {"pay_to": [{**SHAM, "account": "mine-now"}]}
    refused(helper.request("PATCH", f"/providers/{shop}", json=change), "FORBIDDEN")
    assert helper.get(f"/providers/{shop}")["pay_to"] == [SHAM, BANK]
    paid = ok(payer.post("/paid", {"listing_id": baker.sell(shop)["id"], "quantity": 1}), 201)
    assert ok(_do(helper, paid, "received", {}))["state"] == "received"


def test_no_card_number_is_ever_kept(scene) -> None:
    baker, shop = scene[1], scene[2]
    for number in ("4111 1111 1111 1111", "٥٥٥٥-٥٥٥٥-٥٥٥٥-٤٤٤٤"):
        assert is_card_number(number)
        change = {"pay_to": [{**BANK, "account": number}]}
        refused(baker.request("PATCH", f"/providers/{shop}", json=change), "VALIDATION_ERROR")
    for number in ("4111 1111 1111 1112", "0102 3344 55", "SY12 0001 0002 0003 0004"):
        assert not is_card_number(number)
    refused(
        baker.request("PATCH", f"/providers/{shop}", json={"pay_to": [BANK] * 5}),
        "VALIDATION_ERROR",
    )
    assert ok(baker.request("PATCH", f"/providers/{shop}", json={"pay_to": []}))["pay_to"] == []


# --- Limits and time ----------------------------------------------------------
def test_one_request_twice_and_not_too_many(scene) -> None:
    payer, baker, shop = scene
    key, asked = str(uuid.uuid4()), {**YOGHURT, "provider_id": shop}
    first = ok(payer.post("/paid", asked, key=key), 201)
    assert ok(payer.post("/paid", asked, key=key), 201)["id"] == first["id"]
    for _ in range(4):
        ok(payer.post("/paid", asked), 201)
    assert refused(payer.post("/paid", asked), "PAID_LIMIT") == {"max": 5}
    ok(_do(payer, first, "close"))
    ok(payer.post("/paid", asked), 201)
    page = payer.get("/paid", limit=4)
    assert page["has_more"] and len(page["items"]) == 4
    rest = payer.get("/paid", limit=4, cursor=page["next_cursor"])
    assert len(rest["items"]) == 2 and not rest["has_more"]


def test_what_nobody_answers_ends_but_money_on_its_way_does_not(scene, monkeypatch) -> None:
    payer, baker, shop = scene
    bread = baker.sell(shop, pickup_end=in_minutes(60 * 24 * 20))
    asked = ok(payer.post("/paid", {**YOGHURT, "provider_id": shop}), 201)
    unpaid = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 1}), 201)
    sent = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 2}), 201)
    ok(_do(payer, sent, "sent", {"way": "bank"}))
    _later(monkeypatch, days=8)
    # Also before the worker came by.
    seen = {one["id"]: one for one in payer.get("/paid")["items"]}
    assert seen[asked["id"]]["end_reason"] == seen[unpaid["id"]]["end_reason"] == "lapsed"
    assert seen[sent["id"]]["state"] == "sent"
    refused(_do(baker, asked, "price", {"amount": "5"}), "INVALID_STATE")
    with SessionLocal() as db:
        assert sweep(db)["paid"] == 1, "the other one ended when it was touched"
        states = {str(one.id): one.state for one in db.query(PaidForward)}
    assert states == {asked["id"]: "closed", unpaid["id"]: "closed", sent["id"]: "sent"}
    assert ok(_do(baker, sent, "received", {}))["state"] == "received"


def test_leaving_the_service(world: World, scene) -> None:
    payer, baker, shop = scene
    bread = baker.sell(shop)
    open_one = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 1}), 201)
    paid = ok(payer.post("/paid", {"listing_id": bread["id"], "quantity": 1}), 201)
    done = ok(_do(baker, paid, "received", {}))
    goodbye = {"password": "demo12345"}
    refused(baker.request("DELETE", "/users/me", json=goodbye), "PAID_PORTIONS")
    ok(payer.request("DELETE", "/users/me", json=goodbye), 204)
    seen = {one["id"]: one for one in baker.get("/paid", side="shop")["items"]}
    assert seen[open_one["id"]]["end_reason"] == "cancelled"
    assert seen[paid["id"]]["state"] == "received"
    assert "هدى" not in str(seen), "their name went with them"
    world.deal(baker, done["gift"], world.person("سامر"))
    ok(baker.request("DELETE", "/users/me", json=goodbye), 204)


def test_when_the_switch_is_on_a_push_has_words_for_every_state() -> None:
    from app.services.texts import push

    shop = ("asked", "agreed", "sent", "cancelled", "left")
    payer = ("agreed", "declined", "missing", "received", "returned")
    for kind, states in (("paid_shop", shop), ("paid_payer", payer)):
        for state in states:
            for locale in ("ar", "en"):
                data = {"state": state, "title": "خبز", "name": "هدى", "left": 3}
                title, body = push(kind, locale, data)
                assert title and "خبز" in body
