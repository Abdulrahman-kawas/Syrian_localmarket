"""Somebody else keeps it and hands it over; a number for whoever comes (contract, section 25)."""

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
from app.models import Listing
from tests.conftest import requires_db
from tests.world import Person, World, number_now, ok, other_number, refused

pytestmark = requires_db

AWAY: dict[str, Any] = {
    "pickup_place": "third",
    "keeper": {"name": "سمانة أبو سامر", "phone": "0944 111 222"},
    "lat": 33.5102,
    "lng": 36.2913,
    "address_note": "الميدان، جنب الجامع",
}


@pytest.fixture
def giver(world: World) -> Person:
    return world.person("عبد الرحمن")


def _page(world: World, link: str) -> Any:
    return world.client.get(f"/api/v1/keeper/{link}")


def _type(world: World, link: str, claim: dict[str, Any], number: str) -> Any:
    body = {"client_event_id": str(uuid.uuid4()), "claim_id": claim["id"], "number": number}
    return world.client.post(f"/api/v1/keeper/{link}/handover", json=body)


def test_a_shop_leaves_it_with_somebody(world: World, giver) -> None:
    offer = giver.sell(giver.open_shop()["id"], **AWAY, unit_label="كيلو")
    assert offer["keeper"]["phone"] == "+963944111222" and offer["pickup_place"] == "third"
    assert not offer["location_exact"] and offer["area"]["name_ar"]
    taker = world.person("أحمد")
    seen = taker.get(f"/listings/{offer['id']}")
    assert seen["keeper"] is seen["address_note"] is seen["address"] is None
    assert not seen["location"]["exact"]
    assert "سمانة" not in json.dumps(seen, ensure_ascii=False)
    claim = taker.claim(offer, 2)
    pickup = taker.see(claim)["pickup"]
    assert (pickup["place"], pickup["lat"], pickup["lng"]) == ("third", AWAY["lat"], AWAY["lng"])
    assert pickup["address_note"] == AWAY["address_note"]
    assert pickup["keeper"] == {"name": "سمانة أبو سامر", "phone": "+963944111222"}

    link = offer["keeper"]["link"]
    page = ok(_page(world, link))
    assert page["giver_name"] == "فرن الحي" and page["unit_label"] == "كيلو"
    (coming,) = page["people"]
    assert (coming["first_name"], coming["quantity"]) == ("أحمد", 2)
    assert coming["total_price"] == "100.00"
    assert taker.phone not in json.dumps(page) and str(taker.id) not in json.dumps(page)
    right = number_now(claim)
    assert refused(_type(world, link, claim, other_number(right)), "WRONG_CODE")
    page = ok(_type(world, link, claim, right))
    assert page["people"] == [] and page["handed"] == 2
    done = taker.see(claim)
    assert done["state"] == "completed" and done["handover"]["strength"] == 3
    for person in (giver, taker):
        kinds = [n["type"] for n in person.get("/users/me/notices")["items"]]
        assert "handover_done" in kinds
    trail = world.admin().get("/admin/trace", claim_id=claim["id"])
    handed = [e for e in trail["events"] if e["event"] == "handed_over"]
    assert handed[0]["detail"]["keeper"] is True


def test_the_code_of_six_works_as_well(world: World, giver) -> None:
    offer = giver.share(**{**AWAY, "auto_accept": True, "keeper": {"name": "خالتي أم أحمد"}})
    assert offer["keeper"]["phone"] is None
    taker = world.person("هدى")
    claim = taker.claim(offer)
    assert claim["state"] == "reserved", "nobody comes to the giver's home"
    code = taker.see(claim)["proof_kit"]["pickup_code"]
    ok(_type(world, offer["keeper"]["link"], claim, code))
    assert taker.see(claim)["state"] == "completed"


def test_a_link_opens_one_offer_only(world: World, giver) -> None:
    shop = giver.open_shop()["id"]
    offer, other = giver.sell(shop, **AWAY), giver.sell(shop, **AWAY)
    link = offer["keeper"]["link"]
    taker = world.person("هدى")
    claim = taker.claim(other)
    refused(_type(world, link, claim, number_now(claim)), "NOT_FOUND")
    for wrong in (f"{offer['id']}.{'x' * 24}", f"{other['id']}.{link.split('.')[1]}", "x" * 40):
        refused(_page(world, wrong), "NOT_FOUND")
    # Somebody else keeps it now: the old link opens nothing.
    path = f"/listings/{offer['id']}"
    same = ok(giver.request("PATCH", path, json={"title": "خبز أسمر"}))
    assert same["keeper"]["link"] == link
    changed = ok(giver.request("PATCH", path, json={"keeper": {"name": "أبو فادي"}}))
    refused(_page(world, link), "NOT_FOUND")
    ok(_page(world, changed["keeper"]["link"]))
    back = ok(giver.request("PATCH", path, json={"pickup_place": None}))
    assert (back["keeper"], back["pickup_place"]) == (None, "premises")
    assert back["location"]["exact"] and back["location"]["lat"] == 33.5138
    refused(_page(world, changed["keeper"]["link"]), "NOT_FOUND")


@pytest.mark.parametrize(
    ("wrong", "field"),
    [
        ({"keeper": None}, "keeper"),
        ({"pickup_place": None}, "keeper"),
        ({"address_note": None}, "address_note"),
        ({"lat": None}, "lat"),
        ({"keeper": {"name": "أبو سامر", "phone": "abc"}}, "keeper.phone"),
    ],
)
def test_what_is_missing_is_named(giver, wrong, field) -> None:
    body = {**AWAY, **wrong}
    shop = giver.open_shop()["id"]
    from tests.world import offer

    answer = giver.post("/listings", offer(shop, **body))
    assert refused(answer, "VALIDATION_ERROR")["field"] == field


def test_what_is_brought_is_not_for_the_keeper(world: World, giver) -> None:
    offer = giver.sell(giver.open_shop()["id"], **AWAY, delivery={"fee": "5"})
    taker = world.person("هدى")
    to = {"address": {"street": "شارع الجلاء"}, "phone": "0944555666"}
    body = {"listing_id": offer["id"], "quantity": 1, "delivery": to}
    claim = ok(taker.post("/claims", body), 201)
    link = offer["keeper"]["link"]
    assert ok(_page(world, link))["people"] == []
    refused(_type(world, link, claim, number_now(claim)), "NOT_FOUND")


def test_a_number_only_for_whoever_comes_and_not_for_ever(world: World, giver) -> None:
    gift = giver.share(contact_phone="0944 333 444")
    assert gift["contact_phone"] == "+963944333444"
    taker = world.person("هدى")
    assert taker.get(f"/listings/{gift['id']}")["contact_phone"] is None
    claim = taker.claim(gift)
    assert taker.see(claim)["pickup"] is None
    ok(giver.act(claim, "accept"))
    assert taker.see(claim)["pickup"]["phone"] == "+963944333444"
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    kept = giver.sell(giver.open_shop()["id"], **AWAY)
    with SessionLocal() as db:
        past = clock.utcnow() - timedelta(hours=49)
        start = past - timedelta(hours=1)
        db.execute(update(Listing).values(pickup_start=start, pickup_end=past))
        db.commit()
        worker.sweep(db)
        rows = db.query(Listing.keeper, Listing.contact_phone).all()
        assert [tuple(row) for row in rows] == [(None, None)] * 2
    refused(_page(world, kept["keeper"]["link"]), "NOT_FOUND")
