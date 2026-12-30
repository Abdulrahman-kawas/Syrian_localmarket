"""The giver brings it to an address, and is paid by hand there (contract, section 20)."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import update

from app import worker
from app.core import clock
from app.db.session import SessionLocal
from app.models import Claim
from tests.conftest import requires_db
from tests.world import World, ok, refused

pytestmark = requires_db

HOME = {"street": "شارع بغداد", "building": "12", "floor": "3", "landmark": "جنب الصيدلية"}
TO = {"address": HOME, "phone": "0944 555 666"}


@pytest.fixture
def giver(world: World) -> Any:
    return world.person("مازن")


@pytest.fixture
def taker(world: World) -> Any:
    return world.person("سامية")


def _ask(person: Any, listing: Any, **body: Any) -> Any:
    return person.post("/claims", {"listing_id": listing["id"], **body})


def test_a_shop_brings_it_for_a_fee(giver, taker) -> None:
    shop = giver.open_shop()["id"]
    offer = giver.sell(shop, delivery={"pickup": True, "fee": "25"})
    assert offer["delivers"] and offer["delivery"] == {"pickup": True, "fee": "25.00"}
    claim = ok(_ask(taker, offer, quantity=2, delivery=TO), 201)
    price = float(offer["price"])
    assert float(claim["total_price"]) == price * 2 + 25
    brought = {"address": HOME, "phone": "+963944555666", "fee": "25.00"}
    assert claim["delivery"] == brought
    assert giver.see(claim)["delivery"] == brought
    other = ok(_ask(taker, giver.sell(shop, delivery={"fee": "0"})), 201)
    assert other["delivery"] is None, "picked up all the same"


def test_what_does_not_fit_the_offer_is_refused(giver, taker) -> None:
    shop = giver.open_shop()["id"]
    plain = giver.sell(shop)
    assert plain["delivery"] is None and not plain["delivers"]
    assert refused(_ask(taker, plain, delivery=TO), "VALIDATION_ERROR")["field"] == "delivery"
    only = giver.sell(shop, delivery={"pickup": False, "fee": "10"})
    assert refused(_ask(taker, only), "VALIDATION_ERROR")["field"] == "delivery"
    nowhere = {**TO, "address": {"building": "4"}}
    answer = _ask(taker, only, delivery=nowhere)
    assert refused(answer, "VALIDATION_ERROR")["field"] == "delivery.address"
    answer = _ask(taker, only, delivery={**TO, "phone": "abc"})
    assert refused(answer, "VALIDATION_ERROR")["field"] == "delivery.phone"


def test_a_home_sees_the_door_only_after_agreeing(giver, taker) -> None:
    gift = giver.share(delivery={"fee": "0"})
    claim = ok(_ask(taker, gift, delivery=TO), 201)
    assert claim["state"] == "awaiting_giver" and claim["total_price"] is None
    seen = giver.see(claim)["delivery"]
    assert seen["address"]["street"] == HOME["street"]
    assert seen["address"]["building"] is seen["address"]["floor"] is seen["phone"] is None
    ok(giver.act(claim, "accept"))
    assert giver.see(claim)["delivery"]["phone"] == "+963944555666"


def test_the_address_is_forgotten(giver, taker, world: World) -> None:
    shop = giver.open_shop()["id"]
    offer = giver.sell(shop, delivery={"fee": "5"})
    claim = ok(_ask(taker, offer, delivery=TO), 201)
    assert HOME["street"] not in json.dumps(world.person("غريب").get(f"/listings/{offer['id']}"))
    ok(taker.act(claim, "cancel"))
    assert giver.see(claim)["delivery"] is None
    with SessionLocal() as db:
        key = uuid.UUID(claim["id"])
        assert db.get_one(Claim, key).delivery
        past = clock.utcnow() - timedelta(hours=49)
        db.execute(update(Claim).where(Claim.id == key).values(closed_at=past))
        db.commit()
        worker.sweep(db)
        db.expire_all()
        assert db.get_one(Claim, key).delivery is None


def test_the_giver_changes_how_it_reaches_people(giver) -> None:
    offer = giver.sell(giver.open_shop()["id"])
    path = f"/listings/{offer['id']}"
    given = {"delivery": {"pickup": True, "fee": "15"}}
    assert ok(giver.request("PATCH", path, json=given))["delivery"]["fee"] == "15.00"
    assert ok(giver.request("PATCH", path, json={"title": "خبز"}))["delivers"]
    assert not ok(giver.request("PATCH", path, json={"delivery": None}))["delivers"]
