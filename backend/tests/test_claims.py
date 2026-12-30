"""Who may claim, cancel, call, report; and what each side gets to see."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import text

from app.db.session import engine
from tests.conftest import requires_db
from tests.world import World, in_minutes, number_now, ok, refused

pytestmark = requires_db


def notices(person) -> list[str]:
    with engine.connect() as connection:
        return list(
            connection.scalars(
                text("SELECT type FROM notices WHERE user_id = :u ORDER BY id"), {"u": person.id}
            )
        )


def _ask(person, listing, quantity: int = 1) -> Any:
    return person.post("/claims", {"listing_id": listing["id"], "quantity": quantity})


# --- Asking -------------------------------------------------------------------
def test_limits_of_free_claims(world: World) -> None:
    receiver = world.person()
    listing = world.person("ليلى").share(quantity=3)
    first = receiver.claim(listing)
    assert refused(_ask(receiver, listing), "ALREADY_CLAIMED") == {"claim_id": first["id"]}
    other = world.person("ليلى").share()
    assert refused(_ask(receiver, other), "FREE_LIMIT") == {"claim_id": first["id"]}
    assert refused(_ask(world.person(), listing, 2), "VALIDATION_ERROR")["field"] == "quantity"


def test_one_portion_ever_from_the_same_listing(world: World, travel) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    listing = giver.share(quantity=3)
    claim = receiver.claim(listing)
    ok(giver.act(claim, "accept"))
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    refused(_ask(receiver, listing), "ALREADY_CLAIMED")


def test_after_a_cancel_the_same_listing_may_be_asked_again(world: World) -> None:
    receiver = world.person()
    listing = world.person("ليلى").share()
    ok(receiver.act(receiver.claim(listing), "cancel"))
    assert receiver.claim(listing)["state"] == "awaiting_giver"


def test_three_open_claims_in_total(world: World) -> None:
    owner, receiver = world.person("عبد الرحمن"), world.person()
    shop = owner.open_shop()
    for _ in range(3):
        receiver.claim(owner.sell(shop["id"]))
    details = refused(_ask(receiver, owner.sell(shop["id"])), "CLAIM_LIMIT")
    assert details == {"max": 3}


def test_max_per_person_counts_everything_i_took(world: World) -> None:
    owner, receiver = world.person("عبد الرحمن"), world.person()
    listing = owner.sell(owner.open_shop()["id"], max_per_person=4)
    assert refused(_ask(receiver, listing, 5), "NOT_ENOUGH_LEFT") == {"available": 4}
    claim = receiver.claim(listing, 3)
    ok(owner.finish(claim, "live_type", number=number_now(claim)))
    assert refused(_ask(receiver, listing, 2), "NOT_ENOUGH_LEFT") == {"available": 1}
    receiver.claim(listing)
    refused(_ask(receiver, listing), "ALREADY_CLAIMED")


def test_asking_for_more_than_there_is(world: World) -> None:
    owner = world.person("عبد الرحمن")
    listing = owner.sell(owner.open_shop()["id"], quantity=5)
    world.person().claim(listing, 3)
    assert refused(_ask(world.person(), listing, 3), "NOT_ENOUGH_LEFT") == {"available": 2}
    world.person().claim(listing, 2)
    assert owner.get("/listings/" + listing["id"])["status"] == "reserved"
    refused(_ask(world.person(), listing), "ALREADY_TAKEN")


def test_nobody_claims_their_own_food(world: World) -> None:
    giver = world.person("ليلى")
    refused(_ask(giver, giver.share()), "OWN_LISTING")


def test_idempotency_key_is_required_and_repeats_the_answer(world: World) -> None:
    receiver, key = world.person(), str(uuid.uuid4())
    listing = world.person("ليلى").share()
    refused(receiver.request("POST", "/claims", json={"listing_id": listing["id"]}), "BAD_REQUEST")
    first = ok(receiver.post("/claims", {"listing_id": listing["id"]}, key=key), 201)
    again = ok(receiver.post("/claims", {"listing_id": listing["id"]}, key=key), 201)
    assert first["id"] == again["id"]
    refused(_ask(receiver, {"id": str(uuid.uuid4())}), "NOT_FOUND")


def test_a_landmark_may_accept_by_itself(world: World) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    claim = receiver.claim(giver.share(auto_accept=True, pickup_place="landmark"))
    assert claim["state"] == "reserved" and claim["proof_kit"]
    assert claim["pickup"]["address_note"] and claim["counterparty"]["first_name"] == "ليلى"
    body = giver.post("/listings", {**_sakbeh(), "auto_accept": True, "pickup_place": "door"})
    assert refused(body, "VALIDATION_ERROR")["field"] == "auto_accept"


def _sakbeh() -> Any:
    from tests.world import sakbeh

    return sakbeh()


# --- Declining and cancelling -------------------------------------------------
def test_declining_returns_the_portion_without_a_strike(world: World) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    listing = giver.share()
    claim = receiver.claim(listing)
    assert giver.get("/listings/" + listing["id"])["status"] == "reserved"
    done = ok(giver.act(claim, "decline"))
    assert (done["state"], done["end_reason"]) == ("cancelled", "giver_declined")
    assert giver.get("/listings/" + listing["id"])["status"] == "active"
    assert notices(receiver) == ["claim_declined"]
    refused(giver.act(claim, "accept"), "INVALID_STATE")


def test_the_giver_must_say_why_the_receiver_need_not(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    assert refused(giver.act(claim, "cancel", {}), "VALIDATION_ERROR")["field"] == "reason"
    assert refused(giver.act(claim, "cancel", {"reason": "x"}), "VALIDATION_ERROR")
    done = ok(giver.act(claim, "cancel", {"reason": "خلص الأكل"}))
    assert (done["state"], done["end_reason"]) == ("cancelled", "giver_cancelled")
    assert notices(receiver)[-1] == "claim_cancelled"
    seen = receiver.see(claim)
    assert seen["pickup"] is None and seen["proof_kit"] is None, "the address goes at once"
    assert refused(receiver.act(claim, "cancel"), "INVALID_STATE") == {"state": "cancelled"}
    refused(giver.finish(claim, "attest"), "INVALID_STATE")


# --- Nobody at the door -------------------------------------------------------
def test_giver_absent_ends_the_claim_and_pauses_the_home(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()
    refused(giver.act(claim, "giver-absent"), "FORBIDDEN")
    here = {"lat": 33.5142, "lng": 36.2765, "accuracy_m": 12}
    done = ok(receiver.act(claim, "giver-absent", {"device_location": here}))
    assert (done["state"], done["end_reason"]) == ("cancelled", "giver_absent")
    assert giver.get("/listings/" + listing["id"])["status"] == "paused"
    assert notices(giver)[-2:] == ["giver_absent", "listing_paused"]
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert trace["events"][-1]["event"] == "giver_absent"
    assert 30 <= trace["events"][-1]["distance_m"] <= 60
    assert trace["reports"] == []


def test_giver_absent_only_once_the_window_is_open(world: World, travel) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    claim = receiver.claim(giver.share(pickup_start=in_minutes(30)))
    ok(giver.act(claim, "accept"))
    refused(receiver.act(claim, "giver-absent"), "INVALID_STATE")
    travel(minutes=31)
    ok(receiver.act(claim, "giver-absent"))


def test_second_absence_in_a_month_opens_a_report(world: World) -> None:
    giver = world.person("ليلى")
    for _ in range(2):
        receiver = world.person()
        listing = giver.share()
        claim = receiver.claim(listing)
        ok(giver.act(claim, "accept"))
        ok(receiver.act(claim, "giver-absent"))
        ok(giver.request("DELETE", f"/listings/{listing['id']}"), 204)
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert [r["kind"] for r in trace["reports"]] == ["giver_absent_repeat"]
    assert trace["reports"][0]["reporter"] is None


def test_an_absent_shop_keeps_its_other_customers(world: World) -> None:
    owner, receiver = world.person("عبد الرحمن"), world.person()
    listing = owner.sell(owner.open_shop()["id"])
    ok(receiver.act(receiver.claim(listing), "giver-absent"))
    assert owner.get("/listings/" + listing["id"])["status"] == "active"


# --- Phones -------------------------------------------------------------------
def test_each_side_decides_about_its_own_number(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()
    assert claim["counterparty"]["phone"] is None and not claim["my_phone_shared"]
    mine = ok(receiver.act(claim, "share-phone", {"on": True}))
    assert mine["my_phone_shared"] and mine["counterparty"]["phone"] is None
    theirs = giver.see(claim)
    assert theirs["counterparty"]["phone"] == receiver.phone and not theirs["my_phone_shared"]
    ok(giver.act(claim, "share-phone", {"on": True}))
    assert receiver.see(claim)["counterparty"]["phone"] == giver.phone
    ok(receiver.act(claim, "share-phone", {"on": False}))
    assert giver.see(claim)["counterparty"]["phone"] is None
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert [e["event"] for e in trace["events"]].count("phone_shared") == 3
    assert giver.phone not in str([e["detail"] for e in trace["events"]])


def test_shared_numbers_vanish_with_a_cancelled_claim(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(receiver.act(claim, "share-phone", {"on": True}))
    ok(giver.act(claim, "share-phone", {"on": True}))
    ok(receiver.act(claim, "cancel"))
    assert giver.see(claim)["counterparty"]["phone"] is None
    assert receiver.see(claim)["counterparty"]["phone"] is None
    refused(receiver.act(claim, "share-phone", {"on": True}), "INVALID_STATE")


def test_address_stays_two_days_after_the_pickup(world: World, travel) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    travel(hours=47)
    assert receiver.see(claim)["pickup"]["address_note"]
    travel(hours=1, minutes=1)
    assert receiver.see(claim)["pickup"] is None


# --- Reports ------------------------------------------------------------------
def test_illness_freezes_the_batch_and_warns_the_others_at_once(world: World) -> None:
    owner = world.person("سامر")
    listing = owner.sell(owner.open_shop(kind="factory", name="معمل")["id"], quantity=400)
    ate = [world.person(name) for name in ("أول", "تاني", "تالت")]
    claims = [person.claim(listing) for person in ate]
    for claim in claims:
        ok(owner.finish(claim, "live_type", number=number_now(claim)))
    waiting = world.person("ناطر")
    open_claim = waiting.claim(listing)

    refused(waiting.act(open_claim, "report", {"kind": "ill"}), "INVALID_STATE")
    refused(owner.act(claims[0], "report", {"kind": "ill"}), "INVALID_STATE")
    ok(ate[0].act(claims[0], "report", {"kind": "ill", "note": "وجع معدة"}), 201)

    assert owner.get("/listings/" + listing["id"])["status"] == "frozen"
    assert notices(ate[1])[-1] == notices(ate[2])[-1] == "food_hold"
    assert "food_hold" not in notices(ate[0]) + notices(waiting)
    ended = waiting.see(open_claim)
    assert (ended["state"], ended["end_reason"]) == ("cancelled", "safety_freeze")
    assert notices(owner)[-1] == "listing_frozen"
    assert refused(_ask(world.person(), listing), "LISTING_CLOSED") == {"status": "frozen"}
    with engine.connect() as connection:
        data = connection.scalar(text("SELECT data FROM notices WHERE type = 'food_hold' LIMIT 1"))
    assert data == {"listing_id": listing["id"]}, "neutral: no name, no cause"
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert trace["chain_valid"]
    names = [event["event"] for event in trace["events"]]
    assert names[-4:] == ["reported", "cancelled", "frozen", "takers_notified"]
    assert len(trace["takers"]) == 4


def test_illness_a_week_long_everything_else_two_days(world: World, travel) -> None:
    giver, receiver, listing, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    done = receiver.see(claim)
    assert done["can_report_until"]
    travel(hours=48, minutes=1)
    refused(receiver.act(claim, "report", {"kind": "smell"}), "INVALID_STATE")
    travel(days=4)
    ok(receiver.act(claim, "report", {"kind": "ill"}), 201)
    travel(days=2)
    refused(receiver.act(claim, "report", {"kind": "ill"}), "INVALID_STATE")


@pytest.mark.parametrize("kind", ["smell", "mould", "wrong_person", "behaviour", "other"])
def test_other_reports_only_open_a_case(world: World, kind: str) -> None:
    giver, receiver, listing, claim = world.agreed()
    ok(receiver.act(claim, "report", {"kind": kind, "note": "ملاحظة"}), 201)
    assert giver.get("/listings/" + listing["id"])["status"] == "reserved"
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert [(r["kind"], r["status"]) for r in trace["reports"]] == [(kind, "open")]
    assert trace["reports"][0]["reporter"]["id"] == str(receiver.id)


# --- Lists --------------------------------------------------------------------
def test_open_claims_soonest_deadline_first_then_closed_newest_first(world: World) -> None:
    owner, receiver = world.person("عبد الرحمن"), world.person()
    shop = owner.open_shop()
    late = receiver.claim(owner.sell(shop["id"], pickup_end=in_minutes(500)))
    soon = receiver.claim(owner.sell(shop["id"], pickup_end=in_minutes(100)))
    home = receiver.claim(world.person("ليلى").share())
    page = receiver.get("/claims", limit=2)
    assert [c["id"] for c in page["items"]] == [home["id"], soon["id"]] and page["has_more"]
    rest = receiver.get("/claims", limit=2, cursor=page["next_cursor"])
    assert [c["id"] for c in rest["items"]] == [late["id"]] and not rest["has_more"]
    for claim in (late, soon):
        ok(receiver.act(claim, "cancel"))
    closed = receiver.get("/claims", state="closed")
    assert [c["id"] for c in closed["items"]] == [soon["id"], late["id"]]
    assert receiver.get("/claims", role="giver") == {
        "items": [],
        "next_cursor": None,
        "has_more": False,
    }
    given = owner.get("/claims", role="giver", state="closed", provider_id=shop["id"])
    assert [c["role"] for c in given["items"]] == ["giver", "giver"]
    refused(receiver.request("GET", f"/claims?role=giver&provider_id={shop['id']}"), "FORBIDDEN")


def test_overdue_claims_never_show_as_open(world: World, travel) -> None:
    giver, receiver, _, claim = world.agreed()
    travel(minutes=71)
    assert receiver.get("/claims")["items"] == []
    assert giver.get("/claims", role="giver")["items"] == []
    assert receiver.get("/claims", state="closed")["items"][0]["end_reason"] == "receiver_no_show"


def test_record_number_format(world: World) -> None:
    _, _, _, claim = world.agreed()
    import re

    assert re.fullmatch(r"DI-[0-9A-HJKMNP-TV-Z]{4}-[0-9]{3}", claim["record_no"])
