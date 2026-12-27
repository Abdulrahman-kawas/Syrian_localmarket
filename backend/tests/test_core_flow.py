"""Sign up, share a meal, ask, accept, hand over, trace: the spine of the product."""

from __future__ import annotations

import json
import uuid
from typing import Any

import pytest
from sqlalchemy import text

from app.core import proof
from app.db.session import SessionLocal, engine
from tests.conftest import requires_db
from tests.world import (
    World,
    event,
    number_now,
    ok,
    other_number,
    qr_now,
    refused,
)

pytestmark = requires_db


def _latest_code(user_id: str) -> str:
    with SessionLocal() as db:
        code_id = db.scalar(
            text(
                "SELECT id FROM account_codes WHERE user_id = :u ORDER BY created_at DESC LIMIT 1"
            ),
            {"u": user_id},
        )
    return proof.account_code(code_id)


def _sign_up(client, first_name: str, phone: str) -> Any:
    answer = client.post(
        "/api/v1/auth/signup",
        json={
            "first_name": first_name,
            "last_name": "الحلبي",
            "phone": phone,
            "email": f"{uuid.uuid4().hex[:8]}@example.com",
            "password": "كلمة سر طويلة",
            "locale": "ar",
            "channel": "email",
        },
    )
    user_id = ok(answer, 201)["user_id"]
    verified = client.post(
        "/api/v1/auth/verify", json={"user_id": user_id, "code": _latest_code(user_id)}
    )
    return ok(verified)


def test_the_whole_story_through_the_real_api(client, world: World) -> None:
    layla = _sign_up(client, "ليلى", "0944 000 001")
    samia = _sign_up(client, "سامية", "٠٩٤٤٠٠٠٠٠٢")
    assert samia["user"]["phone"] == "+963944000002"

    def call(who: Any, method: str, path: str, body=None):
        headers = {
            "Authorization": f"Bearer {who['access_token']}",
            "Idempotency-Key": str(uuid.uuid4()),
        }
        return client.request(method, f"/api/v1{path}", json=body, headers=headers)

    from tests.world import sakbeh

    listing = ok(call(layla, "POST", "/listings", sakbeh()), 201)
    assert listing["is_mine"] and listing["provider"]["name"] is None
    claim = ok(call(samia, "POST", "/claims", {"listing_id": listing["id"]}), 201)
    assert claim["state"] == "awaiting_giver"
    assert claim["pickup"] is None and claim["proof_kit"] is None
    assert claim["counterparty"]["first_name"] is None

    accepted = ok(call(layla, "POST", f"/claims/{claim['id']}/accept"))
    assert accepted["state"] == "reserved" and accepted["proof_kit"] is None
    mine = ok(call(samia, "GET", f"/claims/{claim['id']}"))
    assert mine["counterparty"]["first_name"] == "ليلى"
    assert mine["pickup"]["address_note"] == "بناية الياسمين، طابق تالت"

    done = ok(
        call(
            layla,
            "POST",
            f"/claims/{claim['id']}/handover",
            event("live_type", number=number_now(claim)),
        )
    )
    assert done["state"] == "completed"
    assert done["handover"]["handed_by_name"] == "ليلى الحلبي"
    me = ok(call(samia, "GET", "/users/me"))
    assert me["completed_pickups"] == 1 and me["live_claims"] == 0

    trace = world.admin().get("/admin/trace", claim_id=claim["id"])
    assert trace["chain_valid"] is True
    assert [e["event"] for e in trace["events"]] == [
        "published",
        "claimed",
        "accepted",
        "address_released",
        "handed_over",
    ]
    last = trace["events"][-1]
    assert (last["giver"]["name"], last["receiver"]["name"]) == ("ليلى الحلبي", "سامية الحلبي")
    assert trace["takers"][0]["person"]["phone"] == "+963944000002"
    assert trace["pickup"]["address_note"] == "بناية الياسمين، طابق تالت"


# --- The five ways to finish --------------------------------------------------
def test_scanned_qr_is_strength_3(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    done = ok(giver.finish(claim, "qr", qr=qr_now(receiver, claim)))
    assert (done["handover"]["strength"], done["handover"]["by_delegate"]) == (3, False)


def test_a_photo_of_the_qr_is_strength_2_and_a_delegate(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    old = qr_now(receiver, claim, minutes_ago=30)
    done = ok(giver.finish(claim, "qr", qr=old))
    assert (done["handover"]["strength"], done["handover"]["by_delegate"]) == (2, True)


def test_typed_number_is_strength_3(world: World) -> None:
    giver, _, _, claim = world.agreed()
    done = ok(giver.finish(claim, "live_type", number=number_now(claim)))
    assert done["handover"]["strength"] == 3


def test_number_typed_in_arabic_digits(world: World) -> None:
    giver, _, _, claim = world.agreed()
    eastern = number_now(claim).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    assert ok(giver.finish(claim, "live_type", number=eastern))["state"] == "completed"


def test_pickup_code_is_strength_2_and_a_delegate(world: World) -> None:
    giver, _, _, claim = world.agreed()
    done = ok(giver.finish(claim, "pickup_code", code=claim["proof_kit"]["pickup_code"]))
    assert (done["handover"]["strength"], done["handover"]["by_delegate"]) == (2, True)


def test_tapped_tile_is_strength_2(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    tiles = _tiles(giver, receiver, claim)
    right = next(t for t in tiles["tiles"] if t == number_now(claim, _shown(receiver, claim)))
    done = ok(giver.finish(claim, "live_tap", number=right))
    assert (done["handover"]["method"], done["handover"]["strength"]) == ("live_tap", 2)


@pytest.mark.parametrize("first", ["giver", "receiver"])
def test_attest_grows_from_1_to_2_when_the_other_agrees(world: World, first: str) -> None:
    giver, receiver, _, claim = world.agreed()
    one, other = (giver, receiver) if first == "giver" else (receiver, giver)
    done = ok(one.finish(claim, "attest"))
    assert done["handover"]["strength"] == 1
    assert done["handover"]["needs_my_confirmation"] is False
    asked = other.see(claim)
    assert asked["handover"]["needs_my_confirmation"] is True
    side = "receiver" if first == "giver" else "giver"
    assert [c["id"] for c in other.get("/claims", role=side)["items"]] == [claim["id"]]
    refused(one.act(claim, "confirm", {"agree": True}), "INVALID_STATE")
    agreed = ok(other.act(claim, "confirm", {"agree": True}))
    assert agreed["handover"]["strength"] == 2
    assert agreed["handover"]["confirmed_at"] and not agreed["handover"]["needs_my_confirmation"]


def test_disputed_attest_does_not_count_as_a_pickup(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(giver.finish(claim, "attest"))
    assert receiver.get("/users/me")["completed_pickups"] == 1
    answer = ok(receiver.act(claim, "confirm", {"agree": False, "note": "ما استلمت شي"}))
    assert answer["handover"]["disputed_at"] and answer["state"] == "completed"
    assert receiver.get("/users/me")["completed_pickups"] == 0
    trace = world.admin().get("/admin/trace", listing_id=claim["listing"]["id"])
    assert trace["events"][-1]["event"] == "disputed"
    assert [r["kind"] for r in trace["reports"]] == ["disputed_handover"]


# --- Presence and tiles -------------------------------------------------------
def _shown(receiver, claim) -> Any:
    return ok(receiver.act(claim, "presence", {"showing_step": None}))["show_step"]


def _tiles(giver, receiver, claim) -> Any:
    """The dance of both phones until nine tiles are on the giver's screen."""
    step = _shown(receiver, claim)
    answer = ok(giver.act(claim, "tiles"))
    assert answer["state"] == "syncing" and answer["tiles"] is None
    told = ok(receiver.act(claim, "presence", {"showing_step": step}))
    ok(receiver.act(claim, "presence", {"showing_step": told["show_step"]}))
    ready = ok(giver.act(claim, "tiles"))
    assert ready["state"] == "ready"
    return ready


def test_tiles_hold_one_number_per_first_digit_and_the_right_one(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    answer = _tiles(giver, receiver, claim)
    assert [t[0] for t in answer["tiles"]] == list("123456789")
    assert number_now(claim, _shown(receiver, claim)) in answer["tiles"]
    assert ok(giver.act(claim, "tiles"))["tiles"] == answer["tiles"], "stable while pinned"


def test_tiles_need_the_receivers_phone(world: World, travel) -> None:
    giver, receiver, _, claim = world.agreed()
    assert ok(giver.act(claim, "tiles"))["state"] == "receiver_absent"
    _shown(receiver, claim)
    travel(seconds=26)
    assert ok(giver.act(claim, "tiles"))["state"] == "receiver_absent"


def test_one_wrong_tap_closes_tapping_for_good(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    tiles = _tiles(giver, receiver, claim)["tiles"]
    step = _shown(receiver, claim)
    wrong = next(t for t in tiles if t != number_now(claim, step))
    details = refused(giver.finish(claim, "live_tap", number=wrong), "WRONG_CODE")
    assert details == {"method": "live_tap", "attempts_left": 0}
    after = ok(receiver.act(claim, "presence", {"showing_step": step}))
    assert after["tap_allowed"] is False and after["show_step"] == step + 1
    assert ok(giver.act(claim, "tiles"))["state"] == "disabled"
    refused(giver.finish(claim, "live_tap", number=number_now(claim, step)), "TAP_DISABLED")
    # The old number was on the tiles, so typing it is closed too; the new one works.
    refused(giver.finish(claim, "live_type", number=number_now(claim, step)), "WRONG_CODE")
    assert ok(giver.finish(claim, "live_type", number=number_now(claim, step + 1)))


def test_typing_a_tile_counts_as_the_tap(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    tiles = _tiles(giver, receiver, claim)["tiles"]
    wrong = next(t for t in tiles if t != number_now(claim, _shown(receiver, claim)))
    details = refused(giver.finish(claim, "live_type", number=wrong), "WRONG_CODE")
    assert details["method"] == "live_tap"
    refused(giver.finish(claim, "live_tap", number=wrong), "TAP_DISABLED")


def test_typing_the_right_tile_is_stored_as_a_tap(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    _tiles(giver, receiver, claim)
    right = number_now(claim, _shown(receiver, claim))
    done = ok(giver.finish(claim, "live_type", number=right))
    assert (done["handover"]["method"], done["handover"]["strength"]) == ("live_tap", 2)


def test_expired_tiles_do_not_use_up_the_try(world: World, travel) -> None:
    giver, receiver, _, claim = world.agreed()
    tiles = _tiles(giver, receiver, claim)["tiles"]
    travel(seconds=121)
    refused(giver.finish(claim, "live_tap", number=tiles[0]), "TILES_EXPIRED")
    assert giver.see(claim)["proof"]["tap_allowed"] is True


# --- Wrong codes, wrong people ------------------------------------------------
def test_five_wrong_numbers_close_typing(world: World) -> None:
    giver, _, _, claim = world.agreed()
    wrong = other_number(number_now(claim))
    for left in (4, 3, 2, 1, 0):
        details = refused(giver.finish(claim, "live_type", number=wrong), "WRONG_CODE")
        assert details == {"method": "live_type", "attempts_left": left}
    refused(giver.finish(claim, "live_type", number=number_now(claim)), "TYPE_DISABLED")
    assert ok(giver.finish(claim, "pickup_code", code=proof.pickup_code(uuid.UUID(claim["id"]))))


def test_wrong_pickup_codes_lock_then_close(world: World, travel) -> None:
    giver, _, _, claim = world.agreed()
    right = claim["proof_kit"]["pickup_code"]
    wrong = f"{(int(right) + 1) % 1_000_000:06d}"
    for left in (4, 3, 2, 1, 0):
        details = refused(giver.finish(claim, "pickup_code", code=wrong), "WRONG_CODE")
        assert details["attempts_left"] == left
    locked = refused(giver.finish(claim, "pickup_code", code=right), "PICKUP_CODE_LOCKED")
    assert locked["locked_until"] == giver.see(claim)["proof"]["code_locked_until"]
    travel(minutes=15, seconds=1)
    assert giver.see(claim)["proof"]["code_attempts_left"] == 5
    for left in (4, 3, 2, 1, 0):
        details = refused(giver.finish(claim, "pickup_code", code=wrong), "WRONG_CODE")
        assert details["attempts_left"] == left
    refused(giver.finish(claim, "pickup_code", code=right), "PICKUP_CODE_DISABLED")


def test_wrong_tries_are_recorded_without_the_digits(world: World) -> None:
    giver, _, _, claim = world.agreed()
    wrong = other_number(number_now(claim))
    refused(giver.finish(claim, "live_type", number=wrong), "WRONG_CODE")
    trace = world.admin().get("/admin/trace", claim_id=claim["id"])
    failed = trace["events"][-1]
    assert (failed["event"], failed["method"]) == ("proof_failed", "live_type")
    assert wrong not in json.dumps(failed)


def test_qr_of_somebody_else(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    _, stranger, _, other = world.agreed()
    details = refused(giver.finish(claim, "qr", qr=qr_now(stranger, other)), "QR_OTHER_CLAIM")
    assert details == {"claim_id": other["id"]}
    good = qr_now(receiver, claim)
    forged = good[:20] + ("A" if good[20] != "A" else "B") + good[21:]
    refused(giver.finish(claim, "qr", qr=forged), "QR_INVALID")
    refused(giver.finish(claim, "qr", qr="https://example.com"), "QR_INVALID")


def test_only_the_two_sides_may_touch_a_claim(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    stranger = world.person("غريب")
    good = {"number": number_now(claim)}
    refused(stranger.finish(claim, "live_type", **good), "FORBIDDEN")
    refused(receiver.finish(claim, "live_type", **good), "FORBIDDEN")
    refused(stranger.finish(claim, "attest"), "FORBIDDEN")
    refused(stranger.request("GET", f"/claims/{claim['id']}"), "FORBIDDEN")
    refused(stranger.act(claim, "presence", {"showing_step": None}), "FORBIDDEN")
    refused(giver.act(claim, "presence", {"showing_step": None}), "FORBIDDEN")
    refused(receiver.act(claim, "tiles"), "FORBIDDEN")
    refused(receiver.act(claim, "accept"), "FORBIDDEN")
    missing = {"id": str(uuid.uuid4())}
    refused(giver.finish(missing, "attest"), "NOT_FOUND")


def test_same_event_twice_gives_the_same_answer(world: World) -> None:
    giver, _, _, claim = world.agreed()
    wrong = event("live_type", number=other_number(number_now(claim)))
    first = refused(giver.act(claim, "handover", wrong), "WRONG_CODE")
    assert refused(giver.act(claim, "handover", wrong), "WRONG_CODE") == first
    assert giver.see(claim)["proof"]["type_attempts_left"] == 4
    good = event("live_type", number=number_now(claim))
    assert ok(giver.act(claim, "handover", good))["state"] == "completed"
    assert ok(giver.act(claim, "handover", good))["state"] == "completed"
    refused(giver.finish(claim, "live_type", number=number_now(claim)), "ALREADY_COMPLETED")


def test_nothing_to_finish_before_the_giver_accepts(world: World) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    claim = receiver.claim(giver.share())
    refused(giver.finish(claim, "attest"), "AWAITING_GIVER")
    refused(giver.act(claim, "tiles"), "AWAITING_GIVER")


# --- The record ---------------------------------------------------------------
def test_custody_rows_cannot_be_changed(world: World) -> None:
    world.agreed()
    for statement in (
        "UPDATE custody_events SET event = 'x'",
        "DELETE FROM custody_events",
        "TRUNCATE custody_events CASCADE",
        "UPDATE party_snapshots SET first_name = 'x'",
        "DELETE FROM party_snapshots",
    ):
        with pytest.raises(Exception, match="append-only"), engine.begin() as connection:
            connection.execute(text(statement))


@pytest.mark.parametrize(
    "tampering",
    [
        "UPDATE custody_events SET event = 'accepted' WHERE seq = 2",
        "UPDATE custody_events SET body = replace(body, '\"claimed\"', '\"cancelled\"') WHERE seq = 2",
        "DELETE FROM custody_events WHERE seq = 2",
        "UPDATE custody_events SET receiver_id = giver_id WHERE seq = 3",
        "UPDATE party_snapshots SET phone = '+963911111111'",
        "UPDATE party_snapshots SET first_name = 'غيره'",
    ],
)
def test_a_tampered_chain_is_noticed(world: World, tampering: str) -> None:
    _, _, listing, _ = world.agreed()
    admin = world.admin()
    assert admin.get("/admin/trace", listing_id=listing["id"])["chain_valid"] is True
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL session_replication_role = replica"))
        assert connection.execute(text(tampering)).rowcount
    assert admin.get("/admin/trace", listing_id=listing["id"])["chain_valid"] is False


def test_trace_is_for_administrators_and_audited(world: World) -> None:
    giver, _, listing, _ = world.agreed()
    refused(giver.request("GET", f"/admin/trace?listing_id={listing['id']}"), "FORBIDDEN")
    admin = world.admin()
    by_person = admin.get("/admin/trace", user_id=str(giver.id))
    assert {e["listing_id"] for e in by_person["items"]} == {listing["id"]}
    with SessionLocal() as db:
        assert db.execute(text("SELECT action, target_type FROM audit")).all() == [
            ("trace_read", "user")
        ]
