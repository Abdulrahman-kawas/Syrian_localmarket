"""Every timer of section 7, with a moved clock and no worker running."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text

from app.core import clock
from app.db.session import engine
from tests.conftest import requires_db
from tests.world import World, in_minutes, number_now, ok, refused

pytestmark = requires_db


def _minutes_from_now(moment: str) -> float:
    return (datetime.fromisoformat(moment) - clock.utcnow()).total_seconds() / 60


def _events(world: World, listing) -> list[str]:
    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert trace["chain_valid"]
    return [event["event"] for event in trace["events"]]


# --- accept_by ----------------------------------------------------------------
def test_giver_has_15_minutes_or_two_hours_when_pickup_is_far(world: World) -> None:
    soon = world.person("ليلى").share()
    assert 14.9 < _minutes_from_now(world.person().claim(soon)["accept_by"]) <= 15
    later = world.person("ليلى").share(pickup_start=in_minutes(130), pickup_end=in_minutes(300))
    assert 119.9 < _minutes_from_now(world.person().claim(later)["accept_by"]) <= 120


def test_accept_by_never_passes_the_pickup_window(world: World) -> None:
    listing = world.person("ليلى").share(pickup_end=in_minutes(5))
    claim = world.person().claim(listing)
    assert claim["accept_by"] == listing["pickup_end"]


def test_a_silent_giver_costs_the_receiver_nothing(world: World, travel) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    listing = giver.share()
    claim = receiver.claim(listing)
    travel(minutes=14, seconds=50)
    assert receiver.see(claim)["state"] == "awaiting_giver"
    travel(seconds=11)
    refused(giver.act(claim, "accept"), "HOLD_EXPIRED")
    refused(giver.act(claim, "decline"), "HOLD_EXPIRED")
    late = receiver.see(claim)
    assert (late["state"], late["end_reason"]) == ("expired", "giver_silent")
    assert receiver.get("/users/me")["free_paused_until"] is None
    assert receiver.get("/listings/" + listing["id"])["quantity_available"] == 1
    types = [n["type"] for n in _notices(receiver)]
    assert types == ["claim_lapsed"]


def _notices(person) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT type, data FROM notices WHERE user_id = :u ORDER BY id"),
            {"u": person.id},
        )
        return [{"type": row.type, "data": row.data} for row in rows]


def test_two_silences_in_a_row_pause_the_offer(world: World, travel) -> None:
    giver = world.person("ليلى")
    listing = giver.share(pickup_end=in_minutes(300))
    for _ in range(2):
        claim = world.person().claim(listing)
        travel(minutes=16)
        assert giver.see(claim)["end_reason"] == "giver_silent"
    assert giver.get("/listings/" + listing["id"])["status"] == "paused"
    assert "listing_paused" in [n["type"] for n in _notices(giver)]
    refused(world.person().post("/claims", {"listing_id": listing["id"]}), "LISTING_CLOSED")
    # Back at home: switch it on again, and the count starts from zero.
    ok(giver.request("PATCH", f"/listings/{listing['id']}", json={"status": "active"}))
    world.person().claim(listing)
    travel(minutes=16)
    ok(world.person().post("/claims", {"listing_id": listing["id"]}), 201)


def test_an_answer_resets_the_count_of_silences(world: World, travel) -> None:
    giver = world.person("ليلى")
    listing = giver.share(pickup_end=in_minutes(300))
    world.person().claim(listing)
    travel(minutes=16)
    ok(giver.act(world.person().claim(listing), "decline"))
    claim = world.person().claim(listing)
    travel(minutes=16)
    assert giver.see(claim)["end_reason"] == "giver_silent"
    assert giver.get("/listings/" + listing["id"])["status"] == "active"


# --- Holds --------------------------------------------------------------------
def test_free_hold_starts_at_acceptance_or_at_the_window(world: World) -> None:
    _, _, _, now = world.agreed()
    assert 59.9 < _minutes_from_now(now["hold_expires_at"]) <= 60
    giver, receiver = world.person("ليلى"), world.person()
    listing = giver.share(pickup_start=in_minutes(60), pickup_end=in_minutes(400), hold_minutes=90)
    claim = receiver.claim(listing)
    accepted = ok(giver.act(claim, "accept"))
    assert 149 < _minutes_from_now(accepted["hold_expires_at"]) <= 150
    short = giver.share(pickup_end=in_minutes(20))
    second = world.person().claim(short)
    assert ok(giver.act(second, "accept"))["hold_expires_at"] == short["pickup_end"]


def test_sale_is_held_until_the_window_ends_at_most_a_day(world: World) -> None:
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop()
    today = owner.sell(shop["id"], pickup_end=in_minutes(300))
    claim = world.person().claim(today, 3)
    assert claim["state"] == "reserved" and claim["accept_by"] is None
    assert claim["hold_expires_at"] == today["pickup_end"]
    assert claim["total_price"] == "150.00"
    week = owner.sell(shop["id"], pickup_end=in_minutes(6 * 24 * 60))
    held = world.person().claim(week)
    assert 24 * 60 - 0.1 < _minutes_from_now(held["hold_expires_at"]) <= 24 * 60


def test_ten_minutes_of_grace_then_the_food_is_free_again(world: World, travel) -> None:
    giver, receiver, listing, claim = world.agreed()
    travel(minutes=69, seconds=50)
    assert receiver.see(claim)["state"] == "reserved"
    assert giver.see(claim)["state"] == "reserved"
    travel(seconds=11)
    refused(giver.finish(claim, "live_type", number=number_now(claim)), "HOLD_EXPIRED")
    # Nobody ran a worker: the next person's request itself frees the portion.
    next_one = world.person("ريم")
    assert next_one.claim(listing)["state"] == "awaiting_giver"
    missed = receiver.see(claim)
    assert (missed["state"], missed["end_reason"]) == ("expired", "receiver_no_show")
    assert missed["pickup"] is None and missed["proof_kit"] is None
    assert _events(world, listing)[-2:] == ["expired", "claimed"]


def test_a_proof_within_the_grace_still_counts(world: World, travel) -> None:
    giver, _, _, claim = world.agreed()
    travel(minutes=69)
    assert ok(giver.finish(claim, "live_type", number=number_now(claim)))["state"] == "completed"


def test_expiry_is_dated_when_it_was_due_not_when_it_was_noticed(world: World, travel) -> None:
    _, receiver, _, claim = world.agreed()
    travel(hours=5)
    receiver.see(claim)
    with engine.connect() as connection:
        due, closed = connection.execute(
            text("SELECT hold_expires_at + interval '10 min', closed_at FROM claims")
        ).one()
    assert due == closed


def test_an_offer_ends_with_its_window(world: World, travel) -> None:
    giver = world.person("ليلى")
    listing = giver.share(pickup_end=in_minutes(30))
    travel(minutes=31)
    assert giver.get("/listings/" + listing["id"])["status"] == "expired"
    answer = world.person().post("/claims", {"listing_id": listing["id"]})
    assert refused(answer, "LISTING_CLOSED") == {"status": "expired"}


# --- No-shows -----------------------------------------------------------------
def _miss(world: World, receiver, travel) -> Any:
    giver = world.person("ليلى")
    claim = receiver.claim(giver.share())
    ok(giver.act(claim, "accept"))
    travel(minutes=71)
    assert receiver.see(claim)["end_reason"] == "receiver_no_show"
    return claim


def test_third_no_show_pauses_free_food_for_a_week_but_not_sales(world: World, travel) -> None:
    receiver = world.person()
    _miss(world, receiver, travel)
    _miss(world, receiver, travel)
    assert receiver.get("/users/me")["free_paused_until"] is None
    _miss(world, receiver, travel)
    until = receiver.get("/users/me")["free_paused_until"]
    assert 7 * 24 * 60 - 5 < _minutes_from_now(until) <= 7 * 24 * 60
    listing = world.person("ليلى").share()
    refusal = refused(receiver.post("/claims", {"listing_id": listing["id"]}), "FREE_PAUSED")
    assert refusal == {"until": until}
    assert receiver.get("/listings/" + listing["id"])["claim_block"] == {
        "code": "FREE_PAUSED",
        "until": until,
    }
    owner = world.person("عبد الرحمن")
    receiver.claim(owner.sell(owner.open_shop()["id"]))
    travel(days=7, minutes=1)
    receiver.claim(world.person("ليلى").share())


def test_no_shows_older_than_30_days_are_forgotten(world: World, travel) -> None:
    receiver = world.person()
    _miss(world, receiver, travel)
    travel(days=31)
    _miss(world, receiver, travel)
    _miss(world, receiver, travel)
    assert receiver.get("/users/me")["free_paused_until"] is None


def test_cancelling_never_counts_as_a_no_show(world: World) -> None:
    receiver = world.person()
    for _ in range(4):
        claim = receiver.claim(world.person("ليلى").share())
        ok(receiver.act(claim, "cancel", {}))
    assert receiver.get("/users/me")["free_paused_until"] is None
    receiver.claim(world.person("ليلى").share())


# --- Collecting addresses -----------------------------------------------------
def test_third_cancel_after_an_address_pauses_home_claims_for_a_day(world: World, travel) -> None:
    receiver = world.person()
    for turn in range(3):
        assert receiver.get("/users/me")["home_claims_paused_until"] is None, turn
        giver = world.person("ليلى")
        claim = receiver.claim(giver.share())
        ok(giver.act(claim, "accept"))
        ok(receiver.act(claim, "cancel", {}))
    until = receiver.get("/users/me")["home_claims_paused_until"]
    assert 24 * 60 - 1 < _minutes_from_now(until) <= 24 * 60
    home = world.person("ليلى").share(pickup_end=in_minutes(600))
    details = refused(receiver.post("/claims", {"listing_id": home["id"]}), "HOME_CLAIMS_PAUSED")
    assert details == {"until": until}
    owner = world.person("عبد الرحمن")
    receiver.claim(owner.sell(owner.open_shop()["id"]))
    travel(hours=24, minutes=1)
    receiver.claim(world.person("ليلى").share())


def test_cancelling_before_the_address_is_harmless(world: World) -> None:
    receiver = world.person()
    for _ in range(4):
        ok(receiver.act(receiver.claim(world.person("ليلى").share()), "cancel"))
    assert receiver.get("/users/me")["home_claims_paused_until"] is None


# --- Sharing out free meals ---------------------------------------------------
def test_who_ate_today_waits_until_an_offer_is_half_an_hour_old(world: World, travel) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    fresh = world.person("ليلى").share()
    details = refused(receiver.post("/claims", {"listing_id": fresh["id"]}), "FREE_COOLDOWN")
    opens = datetime.fromisoformat(details["available_at"])
    assert opens - datetime.fromisoformat(fresh["created_at"]) == timedelta(minutes=30)
    owner = world.person("عبد الرحمن")
    receiver.claim(owner.sell(owner.open_shop()["id"]))
    travel(minutes=31)
    receiver.claim(fresh)


def test_cooldown_ends_after_20_hours(world: World, travel) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    travel(hours=20, minutes=1)
    receiver.claim(world.person("ليلى").share())
