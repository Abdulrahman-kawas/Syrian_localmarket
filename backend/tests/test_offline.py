"""Section 8.5: handovers finished without a network. One test per cell of the table."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import pytest

from app.core import clock
from app.core.types import ts
from tests.conftest import requires_db
from tests.world import Person, World, event, number_now, ok, other_number, qr_now, refused

pytestmark = requires_db

VALID_CODES = ["live_type", "pickup_code", "attest"]
WRONG_NUMBERS = ["live_type", "pickup_code"]


@dataclass
class Meeting:
    """What the giver's phone wrote down while it had no network."""

    world: World
    giver: Person
    receiver: Person
    listing: dict[str, Any]
    claim: dict[str, Any]
    events: dict[str, dict[str, Any]]

    def send(self, name: str, **changes: Any) -> dict[str, Any]:
        written = {**self.events[name], "claim_id": self.claim["id"], **changes}
        answers = ok(self.giver.post("/handovers/sync", {"events": [written]}))
        assert len(answers) == 1
        assert answers[0]["client_event_id"] == written["client_event_id"]
        assert answers[0]["claim_id"] == self.claim["id"]
        return dict(answers[0])

    def trace(self) -> dict[str, Any]:
        found = self.world.admin().get("/admin/trace", listing_id=self.listing["id"])
        assert found["chain_valid"]
        return dict(found)

    def stock(self) -> tuple[int, int, int]:
        page = self.giver.get("/listings/mine", state="live")["items"]
        page += self.giver.get("/listings/mine", state="past")["items"]
        row = next(item for item in page if item["id"] == self.listing["id"])
        return row["quantity_total"], row["quantity_reserved"], row["quantity_handed"]


@pytest.fixture
def meeting(world: World) -> Meeting:
    giver, receiver, listing, claim = world.agreed()
    code = claim["proof_kit"]["pickup_code"]
    events = {
        "qr": event("qr", qr=qr_now(receiver, claim)),
        "live_type": event("live_type", number=number_now(claim)),
        "pickup_code": event("pickup_code", code=code),
        "attest": event("attest"),
        "wrong live_type": event("live_type", number=other_number(number_now(claim))),
        "wrong pickup_code": event("pickup_code", code=f"{(int(code) + 1) % 10**6:06d}"),
    }
    return Meeting(world, giver, receiver, listing, claim, events)


def _strength(name: str) -> tuple[int, bool]:
    return {
        "qr": (3, False),
        "live_type": (2, False),
        "pickup_code": (2, True),
        "attest": (1, False),
    }[name]


def _check_completed(meeting: Meeting, answer: dict[str, Any], name: str) -> None:
    assert (answer["result"], answer["code"]) == ("completed", None)
    done = answer["claim"]["handover"]
    assert (done["strength"], done["by_delegate"]) == _strength(name)
    assert done["occurred_at"] == meeting.events[name]["occurred_at"]
    assert meeting.receiver.see(meeting.claim)["state"] == "completed"


# --- reserved -----------------------------------------------------------------
@pytest.mark.parametrize("name", ["qr", *VALID_CODES])
def test_reserved_with_a_valid_proof(meeting: Meeting, travel, name: str) -> None:
    travel(minutes=30)
    _check_completed(meeting, meeting.send(name), name)
    assert meeting.stock() == (1, 0, 1)


@pytest.mark.parametrize("name", WRONG_NUMBERS)
def test_reserved_with_a_wrong_number_asks_the_receiver(meeting: Meeting, name: str) -> None:
    answer = meeting.send(f"wrong {name}")
    assert (answer["result"], answer["code"]) == ("downgraded", "WRONG_CODE")
    done = answer["claim"]["handover"]
    assert (done["method"], done["strength"]) == ("attest", 1)
    assert meeting.receiver.see(meeting.claim)["handover"]["needs_my_confirmation"]
    assert [e["event"] for e in meeting.trace()["events"]][-2:] == ["proof_failed", "attested"]


# --- expired, unit free -------------------------------------------------------
@pytest.mark.parametrize("name", ["qr", *VALID_CODES])
def test_expired_and_free_again(meeting: Meeting, travel, name: str) -> None:
    travel(hours=2)
    assert meeting.receiver.see(meeting.claim)["state"] == "expired"
    _check_completed(meeting, meeting.send(name), name)
    assert meeting.stock() == (1, 0, 1)


@pytest.mark.parametrize("name", WRONG_NUMBERS)
def test_expired_and_free_again_with_a_wrong_number(meeting: Meeting, travel, name: str) -> None:
    travel(hours=2)
    meeting.receiver.see(meeting.claim)
    answer = meeting.send(f"wrong {name}")
    assert answer["result"] == "downgraded"
    assert answer["claim"]["state"] == "completed" and answer["claim"]["handover"]["strength"] == 1


# --- expired, unit held by somebody else --------------------------------------
@pytest.fixture
def taken_over(meeting: Meeting, travel) -> tuple[Meeting, Person, dict[str, Any]]:
    travel(hours=2)
    somebody = meeting.world.person("ريم")
    claim = somebody.claim(meeting.listing)
    ok(meeting.giver.act(claim, "accept"))
    return meeting, somebody, claim


def test_a_valid_qr_wins_the_unit_back(taken_over) -> None:
    meeting, somebody, newer = taken_over
    _check_completed(meeting, meeting.send("qr"), "qr")
    lost = somebody.see(newer)
    assert (lost["state"], lost["end_reason"]) == ("cancelled", "displaced_by_proof")
    assert lost["pickup"] is None
    assert meeting.stock() == (1, 0, 1)
    names = [e["event"] for e in meeting.trace()["events"]]
    assert names[-2:] == ["displaced", "handed_over"]


@pytest.mark.parametrize("name", [*VALID_CODES, "wrong live_type", "wrong pickup_code"])
def test_anything_weaker_does_not(taken_over, name: str) -> None:
    meeting, somebody, newer = taken_over
    assert meeting.send(name)["result"] == "conflict"
    assert somebody.see(newer)["state"] == "reserved"
    assert meeting.receiver.see(meeting.claim)["state"] == "expired"
    assert meeting.stock() == (1, 1, 0)


# --- expired, all units handed ------------------------------------------------
@pytest.fixture
def all_gone(taken_over: tuple[Meeting, Person, dict[str, Any]]) -> Meeting:
    meeting, _, claim = taken_over
    ok(meeting.giver.finish(claim, "live_type", number=number_now(claim)))
    return meeting


@pytest.mark.parametrize("name", ["qr", *VALID_CODES])
def test_nothing_left_is_a_case_for_an_administrator(all_gone: Meeting, name: str) -> None:
    assert all_gone.send(name)["result"] == "conflict"
    trace = all_gone.trace()
    assert [r["kind"] for r in trace["reports"]] == ["late_proof_conflict"]
    assert trace["events"][-1]["event"] == "late_proof_conflict"
    assert _no_shows(all_gone) == 0, "the strike is removed"


@pytest.mark.parametrize("name", WRONG_NUMBERS)
def test_nothing_left_and_a_wrong_number(all_gone: Meeting, name: str) -> None:
    assert all_gone.send(f"wrong {name}")["result"] == "conflict"
    assert all_gone.trace()["reports"] == []
    assert _no_shows(all_gone) == 1, "a wrong number proves nothing"


def _no_shows(meeting: Meeting) -> int:
    from app.db.session import SessionLocal
    from app.services.lifecycle import no_shows

    with SessionLocal() as db:
        return no_shows(db, meeting.receiver.id)


# --- completed ----------------------------------------------------------------
@pytest.mark.parametrize("name", ["qr", *VALID_CODES, "wrong live_type", "wrong pickup_code"])
def test_completed_already(meeting: Meeting, name: str) -> None:
    ok(meeting.giver.finish(meeting.claim, "live_type", number=number_now(meeting.claim)))
    answer = meeting.send(name)
    assert (answer["result"], answer["code"]) == ("already_completed", None)
    assert answer["claim"]["handover"]["strength"] == 3
    assert meeting.stock() == (1, 0, 1)


# --- cancelled ----------------------------------------------------------------
@pytest.mark.parametrize("name", ["qr", *VALID_CODES])
def test_cancelled_with_a_valid_proof(meeting: Meeting, name: str) -> None:
    ok(meeting.receiver.act(meeting.claim, "cancel"))
    assert meeting.send(name)["result"] == "conflict"
    assert meeting.receiver.see(meeting.claim)["state"] == "cancelled"
    assert meeting.stock() == (1, 0, 0)


@pytest.mark.parametrize("name", WRONG_NUMBERS)
def test_cancelled_with_a_wrong_number(meeting: Meeting, name: str) -> None:
    ok(meeting.receiver.act(meeting.claim, "cancel"))
    answer = meeting.send(f"wrong {name}")
    assert (answer["result"], answer["code"]) == ("rejected", "WRONG_CODE")


# --- When it happened ---------------------------------------------------------
def test_too_old_too_new_or_too_late(meeting: Meeting, travel) -> None:
    now = clock.utcnow()
    before = meeting.send("attest", occurred_at=ts(now - timedelta(minutes=5)))
    assert (before["result"], before["code"]) == ("rejected", "VALIDATION_ERROR")
    ahead = event("attest", occurred_at=ts(now + timedelta(minutes=4)))
    assert meeting.send("attest", **ahead)["result"] == "rejected"
    after_hold = event("attest", occurred_at=ts(now + timedelta(minutes=75)))
    travel(hours=3)
    late = meeting.send("attest", **after_hold)
    assert (late["result"], late["code"]) == ("rejected", "HOLD_EXPIRED")
    travel(hours=71)
    assert meeting.send("qr")["code"] == "HOLD_EXPIRED"


def test_accepted_up_to_72_hours_after_the_hold(meeting: Meeting, travel) -> None:
    travel(hours=72, minutes=50)
    _check_completed(meeting, meeting.send("live_type"), "live_type")


def test_a_late_proof_lifts_the_pause_it_caused(world: World, travel) -> None:
    receiver, proofs = world.person(), []
    for _ in range(3):
        giver = world.person("ليلى")
        claim = receiver.claim(giver.share())
        ok(giver.act(claim, "accept"))
        written = event("live_type", number=number_now(claim), claim_id=claim["id"])
        proofs.append((giver, written))
        travel(minutes=71)
        receiver.see(claim)
    assert receiver.get("/users/me")["free_paused_until"]
    giver, written = proofs[0]
    assert ok(giver.post("/handovers/sync", {"events": [written]}))[0]["result"] == "completed"
    assert receiver.get("/users/me")["free_paused_until"] is None


def test_an_unrelated_proof_does_not_make_a_pause_longer(world: World, travel) -> None:
    receiver = world.person()
    owner = world.person("عبد الرحمن")
    sale = owner.sell(owner.open_shop()["id"], pickup_end=ts(clock.utcnow() + timedelta(days=6)))
    for _ in range(3):
        giver = world.person("ليلى")
        claim = receiver.claim(giver.share())
        ok(giver.act(claim, "accept"))
        travel(minutes=71)
        receiver.see(claim)
    until = receiver.get("/users/me")["free_paused_until"]
    travel(days=1)
    bought = receiver.claim(sale)
    written = event("live_type", number=number_now(bought), claim_id=bought["id"])
    assert ok(owner.post("/handovers/sync", {"events": [written]}))[0]["result"] == "completed"
    assert receiver.get("/users/me")["free_paused_until"] == until


# --- Which proofs -------------------------------------------------------------
def test_tiles_never_work_offline(meeting: Meeting) -> None:
    written = event("live_tap", number=number_now(meeting.claim))
    answer = meeting.send("attest", **written)
    assert (answer["result"], answer["code"]) == ("rejected", "VALIDATION_ERROR")
    assert meeting.receiver.see(meeting.claim)["state"] == "reserved"


def test_qr_problems_are_rejected_not_downgraded(meeting: Meeting) -> None:
    _, stranger, _, other = meeting.world.agreed()
    for text, code in ((qr_now(stranger, other), "QR_OTHER_CLAIM"), ("LM1:ABC", "QR_INVALID")):
        answer = meeting.send("attest", **event("qr", qr=text))
        assert (answer["result"], answer["code"]) == ("rejected", code)
    assert meeting.receiver.see(meeting.claim)["state"] == "reserved"


def test_a_number_from_another_minute_is_wrong(meeting: Meeting) -> None:
    now = clock.utcnow()
    from app.core import proof

    old = number_now(meeting.claim, proof.step_of(now.timestamp()) - 5)
    answer = meeting.send("live_type", number=old)
    assert answer["result"] == "downgraded"


# --- The envelope -------------------------------------------------------------
def test_many_events_in_order_and_twice(world: World, travel) -> None:
    owner = world.person("عبد الرحمن")
    listing = owner.sell(owner.open_shop()["id"])
    people = [world.person() for _ in range(3)]
    claims = [person.claim(listing) for person in people]
    stranger = world.person("غريب")
    events = [{**event("live_type", number=number_now(c)), "claim_id": c["id"]} for c in claims] + [
        {**event("attest"), "claim_id": str(uuid.uuid4())}
    ]
    refusals = ok(stranger.post("/handovers/sync", {"events": events}))
    assert [a["code"] for a in refusals] == ["FORBIDDEN"] * 3 + ["NOT_FOUND"]
    assert all(a["claim"] is None for a in refusals)
    travel(minutes=5)
    first = ok(owner.post("/handovers/sync", {"events": events}))
    assert [a["result"] for a in first] == ["completed"] * 3 + ["rejected"]
    again = ok(owner.post("/handovers/sync", {"events": events}))
    assert [a["result"] for a in again] == [a["result"] for a in first]
    row = owner.get("/listings/mine")["items"][0]
    assert (row["quantity_handed"], row["live_claims"]) == (3, 0)


def test_at_most_fifty_events(world: World) -> None:
    person = world.person()
    many = [{**event("attest"), "claim_id": str(uuid.uuid4())} for _ in range(51)]
    refused(person.post("/handovers/sync", {"events": many}), "VALIDATION_ERROR")
