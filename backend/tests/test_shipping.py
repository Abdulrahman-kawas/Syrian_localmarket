"""Shipping companies (contract, section 31). The ones in here do not exist."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import func, select, text

from app import worker
from app.core import clock
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Claim, DealPair, Listing
from app.services import custody, texts
from tests.conftest import requires_db
from tests.world import World, in_minutes, ok, refused

pytestmark = requires_db

EVERYWHERE = ["SY-DI", "SY-HL", "SY-HM"]
COMPANY = {
    "name_ar": "شركة التجربة",
    "name_en": "Example Shipping",
    "phone": "011 222 3344",
    "governorates": EVERYWHERE,
    "days": 3,
    "collects": True,
    "fee_same": "15",
    "fee_other": "30",
}
STREET = {"street": "شارع النيل", "building": "7", "floor": "2", "landmark": "فوق الفرن"}
TWO_DAYS = 48 * 60


@pytest.fixture(autouse=True)
def unlocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "shipping", True)


@pytest.fixture
def giver(world: World) -> Any:
    return world.person("مازن")


@pytest.fixture
def taker(world: World) -> Any:
    return world.person("سامية")


@pytest.fixture
def company(world: World) -> Any:
    return ok(world.admin().post("/admin/carriers", COMPANY), 201)


def _to(company: Any, **changes: Any) -> dict[str, Any]:
    body = {
        "carrier_id": company["id"],
        "governorate": "SY-HL",
        "town": "حلب، السريان",
        "name": "سامية العلي",
        "phone": "0944 555 666",
        "address": STREET,
    }
    return {**body, **changes}


def _ask(person: Any, listing: Any, company: Any, quantity: int = 1, **changes: Any) -> Any:
    body = {"listing_id": listing["id"], "quantity": quantity, "shipping": _to(company, **changes)}
    return person.post("/claims", body)


def _stock(listing: Any) -> tuple[int, int]:
    with SessionLocal() as db:
        row = db.get_one(Listing, uuid.UUID(listing["id"]))
        assert custody.chain_is_valid(db, row.id)
        return row.qty_reserved, row.qty_handed


def _expiring(days: int) -> dict[str, Any]:
    date = clock.today() + timedelta(days=days)
    return {"expiry_date": date.isoformat(), "expiry_class": "best_before"}


def _offer(giver: Any, company: Any, **changes: Any) -> Any:
    return giver.sell(giver.open_shop()["id"], carriers=[company["id"]], **changes)


def _way(world: World, giver: Any, taker: Any, company: Any, **changes: Any) -> tuple[Any, Any]:
    """An offer, and one of it that a company is bringing."""
    offer = _offer(giver, company, **changes)
    claim = ok(_ask(taker, offer, company), 201)
    return offer, ok(giver.act(claim, "sent", {"ref": "A-100"}))


def _shipping_notices(person: Any) -> list[str]:
    items = person.get("/users/me/notices")["items"]
    return [item["data"]["state"] for item in items if item["type"] == "shipping"]


# --- Locked -------------------------------------------------------------------
def test_while_locked_nothing_is_shipped(world, giver, taker, company, monkeypatch) -> None:
    offer = _offer(giver, company)
    claim = ok(_ask(taker, offer, company), 201)
    monkeypatch.setattr(settings, "shipping", False)
    assert ok(world.look("/config"))["features"]["shipping"] is False
    assert refused(taker.request("GET", "/carriers"), "FEATURE_OFF") == {"feature": "shipping"}
    shown = taker.get(f"/listings/{offer['id']}")
    assert shown["carriers"] == [] and shown["carrier_ids"] is None and not shown["ships"]
    refused(_ask(world.person("ليلى"), offer, company), "FEATURE_OFF")
    shop = offer["provider"]["id"]
    body = {"provider_id": shop, "carriers": [company["id"]]}
    answer = giver.request("PATCH", f"/listings/{giver.sell(shop)['id']}", json=body)
    refused(answer, "FEATURE_OFF")
    # What is reserved already goes its way.
    assert ok(giver.act(claim, "sent"))["shipping"]["sent_at"]
    assert ok(taker.finish(claim, "attest"))["state"] == "completed"


# --- Kept by the administrator --------------------------------------------------
def test_companies_are_kept_by_administrators(world, giver, company) -> None:
    admin = world.admin()
    assert company["phone"] == "+963112223344" and company["is_on"]
    assert (company["fee_same"], company["fee_other"]) == ("15.00", "30.00")
    for path, method in (("/admin/carriers", "GET"), ("/admin/carriers", "POST")):
        refused(giver.request(method, path, json=COMPANY), "FORBIDDEN")
    bad = admin.post("/admin/carriers", {**COMPANY, "phone": "abc"})
    assert refused(bad, "VALIDATION_ERROR")["field"] == "phone"
    wrongs: list[dict[str, Any]] = [
        {"governorates": []},
        {"days": 0},
        {"days": 15},
        {"name_ar": " "},
        {"x": 1},
    ]
    for wrong in wrongs:
        refused(admin.post("/admin/carriers", {**COMPANY, **wrong}), "VALIDATION_ERROR")
    path = f"/admin/carriers/{company['id']}"
    refused(admin.request("PATCH", path, json={"days": 99}), "VALIDATION_ERROR")
    changed = ok(admin.request("PATCH", path, json={"days": 2, "phone": None}))
    assert changed["days"] == 2 and changed["phone"] is None and changed["collects"]
    refused(
        admin.request("PATCH", f"/admin/carriers/{uuid.uuid4()}", json={"days": 2}), "NOT_FOUND"
    )
    _offer(giver, company)
    listed = admin.get("/admin/carriers")
    assert listed["open"] and [(row["offers"], row["on_the_way"]) for row in listed["items"]] == [
        (1, 0)
    ]
    acts = [row["action"] for row in admin.get("/admin/audit")["items"]]
    assert acts.count("carrier_add") == 1 and acts.count("carrier_edit") == 1


def test_a_company_that_is_off_is_not_offered(world, giver, taker, company) -> None:
    offer = _offer(giver, company)
    claim = ok(_ask(taker, offer, company), 201)
    assert giver.get("/carriers")["mine"] == [company["id"]]
    off = {"is_on": False}
    ok(world.admin().request("PATCH", f"/admin/carriers/{company['id']}", json=off))
    assert giver.get("/carriers") == {"items": [], "mine": []}
    assert taker.get(f"/listings/{offer['id']}")["carriers"] == []
    assert giver.get(f"/listings/{offer['id']}")["carrier_ids"] == [company["id"]]
    refused(_ask(world.person("ليلى"), offer, company), "VALIDATION_ERROR")
    assert ok(giver.act(claim, "sent"))["shipping"]["carrier"]["name_en"] == "Example Shipping"


# --- Which company can take what ----------------------------------------------------
def test_a_company_only_takes_what_it_can_bring(world, giver, company) -> None:
    admin, shop = world.admin(), giver.open_shop()["id"]
    plain = {**COMPANY, "collects": False}
    unpaid = ok(admin.post("/admin/carriers", plain), 201)["id"]
    cold = ok(admin.post("/admin/carriers", {**COMPANY, "cold": True}), 201)["id"]
    far = ok(admin.post("/admin/carriers", {**COMPANY, "governorates": ["SY-HL"]}), 201)["id"]
    usual = company["id"]

    def chosen(carrier: str, **changes: Any) -> Any:
        from tests.world import offer

        return giver.post("/listings", offer(shop, carriers=[carrier], **changes))

    gift = {"offer_type": "free", "price": None, "original_price": None}
    ok(chosen(usual), 201)
    ok(chosen(cold, category="meat"), 201)
    ok(chosen(unpaid, **gift), 201)
    ok(chosen(usual, **_expiring(4)), 201)
    for answer in (
        chosen(unpaid),
        chosen(far),
        chosen(usual, category="meat"),
        chosen(usual, category="cooked"),
        chosen(usual, cooked_at=in_minutes(-5)),
        chosen(usual, **_expiring(3)),
        chosen(str(uuid.uuid4())),
    ):
        assert refused(answer, "VALIDATION_ERROR")["field"] == "carriers"


def test_it_is_left_out_once_it_would_come_too_late(giver, taker, company, travel) -> None:
    offer = _offer(giver, company, pickup_end=in_minutes(4 * 24 * 60 - 1500), **_expiring(4))
    shown = taker.get(f"/listings/{offer['id']}")
    assert shown["ships"] and [one["id"] for one in shown["carriers"]] == [company["id"]]
    travel(days=1)
    shown = taker.get(f"/listings/{offer['id']}")
    assert not shown["ships"] and shown["carriers"] == []
    answer = _ask(taker, offer, company)
    assert refused(answer, "VALIDATION_ERROR")["field"] == "shipping.carrier_id"


def test_the_company_must_have_it_early_enough(giver, taker, company) -> None:
    offer = _offer(giver, company, **_expiring(4))
    claim = ok(_ask(taker, offer, company), 201)
    latest = clock.end_of_day(clock.today() + timedelta(days=1))
    assert claim["hold_expires_at"] == latest.strftime("%Y-%m-%dT%H:%M:%SZ")


# --- Reserving -------------------------------------------------------------------
def test_the_fee_is_in_no_total(world, giver, taker, company) -> None:
    offer = _offer(giver, company)
    assert ok(world.look(f"/public/offers/{offer['id']}"))["ships"]
    claim = ok(_ask(taker, offer, company, quantity=2), 201)
    assert claim["total_price"] == "100.00" and claim["state"] == "reserved"
    way = claim["shipping"]
    assert way["fee_from"] == "30.00" and way["sent_at"] is None and not way["office"]
    assert (way["governorate"], way["town"], way["name"]) == (
        "SY-HL",
        "حلب، السريان",
        "سامية العلي",
    )
    assert claim["delivery"] == {"address": STREET, "phone": "+963944555666", "fee": "0.00"}
    assert giver.see(claim)["shipping"] == way
    near = ok(_ask(world.person("ليلى"), offer, company, governorate="SY-DI"), 201)
    assert near["shipping"]["fee_from"] == "15.00"


def test_what_does_not_fit_is_refused(world, giver, taker, company) -> None:
    offer = _offer(giver, company)

    def field(answer: Any) -> Any:
        return refused(answer, "VALIDATION_ERROR")["field"]

    assert field(_ask(taker, offer, company, governorate="SY-DY")) == "shipping.governorate"
    assert field(_ask(taker, offer, company, address={"floor": "2"})) == "shipping.address"
    assert field(_ask(taker, offer, company, phone="abc")) == "shipping.phone"
    plain = giver.sell(offer["provider"]["id"])
    assert field(_ask(taker, plain, company)) == "shipping.carrier_id"
    both = {
        "listing_id": offer["id"],
        "shipping": _to(company),
        "delivery": {"address": STREET, "phone": "0944555666"},
    }
    assert field(taker.post("/claims", both)) == "shipping"
    path = f"/admin/carriers/{company['id']}"
    ok(world.admin().request("PATCH", path, json={"to_door": False}))
    assert field(_ask(taker, offer, company)) == "shipping.office"
    at_office = ok(_ask(taker, offer, company, office=True, address={}), 201)
    assert at_office["shipping"]["office"]


def test_the_customer_changes_until_the_company_has_it(world, giver, taker, company) -> None:
    second = ok(world.admin().post("/admin/carriers", {**COMPANY, "name_ar": "التانية"}), 201)
    offer = giver.sell(giver.open_shop()["id"], carriers=[company["id"], second["id"]])
    claim = ok(_ask(taker, offer, company), 201)
    path = f"/claims/{claim['id']}/shipping"
    other = ok(taker.request("PUT", path, json=_to(second, town="حمص", governorate="SY-HM")))
    assert other["shipping"]["carrier"]["id"] == second["id"] and other["shipping"]["town"] == "حمص"
    assert _shipping_notices(giver) == ["changed"]
    ok(taker.request("PUT", path, json=_to(second, town="حمص", governorate="SY-HM")))
    assert _shipping_notices(giver) == ["changed"], "nothing new, nothing told"
    refused(giver.request("PUT", path, json=_to(company)), "FORBIDDEN")
    refused(world.person("غريب").request("PUT", path, json=_to(company)), "FORBIDDEN")
    ok(giver.act(claim, "sent"))
    refused(taker.request("PUT", path, json=_to(company)), "ALREADY_SENT")
    refused(taker.act(claim, "cancel"), "ALREADY_SENT")
    refused(giver.act(claim, "cancel", {"reason": "غيرت رأيي"}), "ALREADY_SENT")


def test_either_side_cancels_before(giver, taker, company) -> None:
    offer = _offer(giver, company)
    first = ok(_ask(taker, offer, company), 201)
    assert ok(taker.act(first, "cancel"))["end_reason"] == "receiver_cancelled"
    second = ok(_ask(taker, offer, company), 201)
    ok(giver.act(second, "cancel", {"reason": "ما ضل منه"}))
    assert _stock(offer) == (0, 0)


# --- On its way --------------------------------------------------------------------
def test_from_the_shop_to_the_customer(world, giver, taker, company) -> None:
    offer, claim = _way(world, giver, taker, company)
    assert claim["state"] == "reserved" and claim["shipping"]["ref"] == "A-100"
    assert _stock(offer) == (0, 1), "it has left the shop"
    assert _shipping_notices(taker) == ["sent"]
    mine = taker.see(claim)
    assert mine["proof_kit"] is None, "nobody is there to show it to"
    refused(giver.request("POST", f"/claims/{claim['id']}/tiles"), "ALREADY_SENT")
    refused(giver.finish(claim, "attest"), "ALREADY_SENT")
    refused(giver.finish(claim, "pickup_code", code="123456"), "ALREADY_SENT")
    assert ok(giver.act(claim, "sent", {"ref": "A-200"}))["shipping"]["ref"] == "A-200"
    assert ok(giver.act(claim, "sent"))["shipping"]["ref"] == "A-200"
    done = ok(taker.finish(claim, "attest"))
    handover = done["handover"]
    assert done["state"] == "completed" and handover["strength"] == 2
    assert handover["confirmed_at"] and not handover["needs_my_confirmation"]
    assert _stock(offer) == (0, 1)
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(DealPair)) == 1, "it counts for trust"
    trace = world.admin().get("/admin/trace", claim_id=claim["id"])
    events = [line["event"] for line in trace["events"]]
    assert events[-3:] == ["claimed", "shipped", "handed_over"]


def test_the_invoice_is_without_the_fee(world, giver, taker, company) -> None:
    _, claim = _way(world, giver, taker, company)
    ref = ok(taker.finish(claim, "attest"))["invoice"]
    invoice = taker.get(f"/invoices/{ref['id']}")
    assert invoice["total"] == "50.00"
    with SessionLocal() as db:
        content = db.scalar(text("SELECT content FROM invoices"))
    assert content["way"] == "shipping" and content["delivery_fee"] is None
    assert content["company"]["ar"] == "شركة التجربة" and "30" not in json.dumps(content["lines"])
    for lang in ("ar", "en"):
        answer = taker.request("POST", f"/invoices/{ref['id']}/pdf", params={"lang": lang})
        assert answer.status_code == 200 and answer.content.startswith(b"%PDF")


def test_it_comes_back(world, giver, taker, company) -> None:
    offer, claim = _way(world, giver, taker, company)
    refused(taker.act(claim, "returned"), "FORBIDDEN")
    back = ok(giver.act(claim, "returned"))
    assert back["state"] == "cancelled" and back["end_reason"] == "returned"
    assert _stock(offer) == (0, 0)
    assert _shipping_notices(taker) == ["returned", "sent"]
    refused(giver.act(claim, "returned"), "INVALID_STATE")
    again = ok(_ask(taker, offer, company), 201)
    refused(giver.act(again, "returned"), "INVALID_STATE")


def test_the_next_in_line_gets_what_came_back(world, giver, taker, company) -> None:
    offer, claim = _way(world, giver, taker, company, quantity=1)
    assert taker.get(f"/listings/{offer['id']}")["status"] == "sold_out"
    ok(giver.act(claim, "returned"))
    assert taker.get(f"/listings/{offer['id']}")["status"] == "active"


def test_nobody_says_a_word(world, giver, taker, company, travel) -> None:
    offer, claim = _way(world, giver, taker, company)
    travel(days=6, hours=23)
    assert taker.see(claim)["state"] == "reserved"
    travel(hours=2)
    with SessionLocal() as db:
        worker.end_overdue_claims(db)
    seen = taker.see(claim)
    assert seen["state"] == "completed" and seen["handover"]["strength"] == 1
    assert seen["handover"]["needs_my_confirmation"] and _stock(offer) == (0, 1)
    assert _shipping_notices(taker) == ["ask", "sent"]
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(DealPair)) == 0, "one word is no proof"
    travel(days=2)
    no = ok(taker.post(f"/claims/{claim['id']}/confirm", {"agree": False, "note": "ما وصل شي"}))
    assert no["handover"]["disputed_at"]
    kinds = [row["kind"] for row in world.admin().get("/admin/reports")["items"]]
    assert kinds == ["disputed_handover"]


def test_late_but_it_did_arrive(world, giver, taker, company, travel) -> None:
    """The week is over and the worker has not been by yet."""
    _, claim = _way(world, giver, taker, company)
    travel(days=8)
    assert ok(taker.finish(claim, "attest"))["handover"]["strength"] == 2


def test_never_sent_costs_the_customer_nothing(giver, taker, company, travel) -> None:
    offer = giver.share(
        category="pantry", cooked_at=None, carriers=[company["id"]], auto_accept=True
    )
    claim = ok(_ask(taker, offer, company), 201)
    travel(minutes=TWO_DAYS + 11)
    over = taker.see(claim)
    assert over["state"] == "expired" and over["end_reason"] == "not_sent"
    assert _shipping_notices(taker) == _shipping_notices(giver) == ["late"]
    with SessionLocal() as db:
        from app.services.lifecycle import no_shows

        assert no_shows(db, taker.id) == 0
    # The company did get it, and the giver only says so now.
    late = ok(giver.act(claim, "sent"))
    assert late["state"] == "reserved" and late["shipping"]["sent_at"]
    assert _stock(offer) == (0, 1)
    assert ok(taker.finish(claim, "attest"))["state"] == "completed"


def test_said_too_late(giver, taker, company, travel) -> None:
    offer = _offer(giver, company, quantity=1, pickup_end=in_minutes(9 * 24 * 60))
    claim = ok(_ask(taker, offer, company), 201)
    travel(minutes=TWO_DAYS + 11)
    ok(_ask(taker, offer, company), 201)
    refused(giver.act(claim, "sent"), "HOLD_EXPIRED")
    assert _stock(offer) == (1, 0)
    travel(days=3)
    refused(giver.act(claim, "sent"), "HOLD_EXPIRED")


def test_what_is_on_its_way_keeps_nobody_from_the_next(world, giver, taker, company) -> None:
    shop = giver.open_shop()["id"]
    gift = {"offer_type": "free", "price": None, "original_price": None}
    for _ in range(4):
        offer = giver.sell(shop, carriers=[company["id"]], **gift)
        ok(giver.act(ok(_ask(taker, offer, company), 201), "sent"))
    taker.claim(giver.sell(shop, **gift))
    refused(taker.post("/claims", {"listing_id": giver.sell(shop, **gift)["id"]}), "FREE_LIMIT")


def test_the_offer_goes_and_the_parcel_arrives(world, giver, taker, company) -> None:
    offer, claim = _way(world, giver, taker, company)
    ok(giver.request("DELETE", f"/listings/{offer['id']}"), 204)
    assert ok(taker.finish(claim, "attest"))["state"] == "completed"
    assert _stock(offer) == (0, 1)


def test_unsafe_food_is_stopped_on_its_way(world, giver, taker, company) -> None:
    offer, claim = _way(world, giver, taker, company)
    other = world.person("ليلى")
    collected = other.claim(offer)
    code = other.see(collected)["proof_kit"]["pickup_code"]
    ok(giver.finish(collected, "pickup_code", code=code))
    ok(other.post(f"/claims/{collected['id']}/report", {"kind": "ill"}), 201)
    seen = taker.see(claim)
    assert seen["state"] == "cancelled" and seen["end_reason"] == "safety_freeze"
    assert "food_hold" in [n["type"] for n in taker.get("/users/me/notices")["items"]]
    assert _stock(offer) == (0, 1)


def test_a_suspended_customer_still_gets_what_was_sent(world, giver, taker, company) -> None:
    _, claim = _way(world, giver, taker, company)
    body = {"on": True, "reason": "تجربة"}
    ok(world.admin().post(f"/admin/users/{taker.id}/suspend", body))
    assert giver.see(claim)["state"] == "reserved"


# --- Who sees what --------------------------------------------------------------------
def test_a_home_and_its_customer_stay_private(world, giver, taker, company) -> None:
    offer = giver.share(category="pantry", cooked_at=None, carriers=[company["id"]])
    claim = ok(_ask(taker, offer, company), 201)
    assert claim["state"] == "awaiting_giver"
    refused(giver.act(claim, "sent"), "AWAITING_GIVER")
    before = giver.see(claim)
    assert before["shipping"]["town"] == "حلب، السريان" and before["shipping"]["name"] is None
    assert before["delivery"]["phone"] is before["delivery"]["address"]["building"] is None
    ok(giver.act(claim, "accept"))
    assert giver.see(claim)["shipping"]["name"] == "سامية العلي"
    assert taker.see(claim)["pickup"] is None, "the company fetches it, not the customer"
    stranger = json.dumps(world.person("غريب").get(f"/listings/{offer['id']}"))
    assert "السريان" not in stranger and "0944" not in stranger
    trace = json.dumps(world.admin().get("/admin/trace", claim_id=claim["id"]), ensure_ascii=False)
    assert "السريان" not in trace and "address_released" not in trace
    refused(taker.act(claim, "giver-absent"), "INVALID_STATE")


def test_name_and_address_are_forgotten(world, giver, taker, company, travel) -> None:
    _, claim = _way(world, giver, taker, company)
    ok(taker.finish(claim, "attest"))
    assert giver.see(claim)["shipping"]["name"]
    travel(hours=49)
    with SessionLocal() as db:
        worker.sweep(db)
        assert db.get_one(Claim, uuid.UUID(claim["id"])).delivery is None
    seen = giver.see(claim)["shipping"]
    assert seen["name"] is seen["town"] is seen["fee_from"] is None
    assert seen["carrier"]["name_ar"] == "شركة التجربة", "which company it was stays"


def test_portions_somebody_paid_for_are_not_shipped(giver, company) -> None:
    offer = giver.sell(giver.open_shop()["id"])
    with SessionLocal() as db:
        db.get_one(Listing, uuid.UUID(offer["id"])).paid_forward = True
        db.commit()
    body = {"carriers": [company["id"]]}
    answer = giver.request("PATCH", f"/listings/{offer['id']}", json=body)
    assert refused(answer, "VALIDATION_ERROR")["field"] == "carriers"


def test_companies_change_while_somebody_has_reserved(world, giver, taker, company) -> None:
    offer = _offer(giver, company)
    claim = ok(_ask(taker, offer, company), 201)
    path = f"/listings/{offer['id']}"
    assert ok(giver.request("PATCH", path, json={"carriers": []}))["carrier_ids"] == []
    assert ok(giver.act(claim, "sent"))["shipping"]["carrier"]["id"] == company["id"]


def test_the_words_on_a_phone() -> None:
    data = {"title": "برغل", "company_ar": "شركة التجربة", "company_en": "Example Shipping"}
    for state in ("changed", "sent", "returned", "ask"):
        for locale, name in (("ar", "شركة التجربة"), ("en", "Example Shipping")):
            title, body = texts.push("shipping", locale, {**data, "state": state})
            assert title and "برغل" in body and name in body
