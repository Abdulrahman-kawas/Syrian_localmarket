"""The line for an offer somebody else has reserved (contract, section 24)."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, NamedTuple

import pytest

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Claim, Listing, Wait
from app.services import waits
from app.worker import end_overdue_claims
from tests.conftest import requires_db
from tests.world import Person, World, in_minutes, ok, refused

pytestmark = requires_db


@pytest.fixture(autouse=True)
def _no_cooldown(monkeypatch) -> None:
    monkeypatch.setattr(settings, "free_cooldown_hours", 0)


class Scene(NamedTuple):
    owner: Person
    shop: str
    tray: dict[str, Any]
    first: Person
    held: dict[str, Any]


def _sell(owner: Person, shop: str, **changes: Any) -> Any:
    """For two days, so that a reservation ends before the offer does."""
    return owner.sell(shop, **{"pickup_end": in_minutes(60 * 48), "quantity": 1, **changes})


@pytest.fixture
def scene(world: World) -> Scene:
    """One tray at a sweet shop, and somebody has reserved it."""
    owner, first = world.person("كريم"), world.person("رنا")
    shop = owner.open_shop()["id"]
    tray = _sell(owner, shop, title="صينية بقلاوة")
    return Scene(owner, shop, tray, first, first.claim(tray))


def _wait(person: Person, listing: dict[str, Any]) -> Any:
    return person.post(f"/listings/{listing['id']}/wait")


def _told(person: Person, kind: str) -> list[dict[str, Any]]:
    return [n["data"] for n in person.get("/users/me/notices")["items"] if n["type"] == kind]


def _line(person: Person, listing: dict[str, Any]) -> Any:
    return person.get(f"/listings/{listing['id']}")["line"]


# --- The way it is meant ------------------------------------------------------
def test_who_waits_gets_it_when_nobody_comes(world: World, scene, travel) -> None:
    owner, shop, tray, _, held = scene
    second, third = world.person("أحمد"), world.person("هدى")
    seen = _line(second, tray)
    assert seen == {
        "waiting": 0,
        "place": None,
        "until": held["hold_expires_at"],
        "can_join": True,
    }
    assert ok(_wait(second, tray), 201)["place"] == 1
    assert ok(_wait(second, tray), 201)["place"] == 1, "asking twice changes nothing"
    assert ok(_wait(third, tray), 201) == {
        "waiting": 2,
        "place": 2,
        "until": held["hold_expires_at"],
        "can_join": False,
    }
    assert [n["name"] for n in _told(owner, "wait_new")] == ["هدى", "أحمد"]
    (mine,) = owner.get("/listings/mine", provider_id=shop)["items"]
    assert (mine["live_claims"], mine["waiting"]) == (1, 2)

    travel(hours=25)
    with SessionLocal() as db:
        assert end_overdue_claims(db) == 1
    (claim,) = second.get("/claims")["items"]
    assert (claim["state"], claim["quantity"], claim["total_price"]) == ("reserved", 1, "50.00")
    (told,) = _told(second, "turn_ready")
    assert told["claim_id"] == claim["id"] and told["until"] == claim["hold_expires_at"]
    assert _told(third, "turn_ready") == [] and _line(third, tray)["place"] == 1
    assert _line(second, tray)["place"] is None
    assert [n["name"] for n in _told(owner, "claim_new")] == ["أحمد", "رنا"]


def test_a_cancelled_reservation_goes_to_whoever_is_next(world: World, scene) -> None:
    owner, _, tray, first, held = scene
    second, third, late = (world.person(name) for name in ("أحمد", "هدى", "سليم"))
    _wait(second, tray)
    _wait(third, tray)
    ok(owner.act(held, "cancel", {"reason": "ما عاد بدها ياها"}))
    (claim,) = second.get("/claims")["items"]
    assert claim["state"] == "reserved"
    refused(late.post("/claims", {"listing_id": tray["id"]}), "ALREADY_TAKEN")
    ok(second.act(claim, "cancel"))
    assert third.get("/claims")["items"][0]["state"] == "reserved"


def test_more_stock_goes_to_the_line_first(world: World, scene) -> None:
    owner, _, tray, *_ = scene
    second = world.person("أحمد")
    _wait(second, tray)
    after = ok(
        owner.request("PUT", f"/listings/{tray['id']}/stock", json={"quantity_available": 2})
    )
    assert after["quantity_available"] == 1, "one of the two was waited for"
    assert second.get("/claims")["items"][0]["state"] == "reserved"


def test_a_home_is_asked_before_the_next_person_gets_it(world: World) -> None:
    giver, first, second = (world.person(name) for name in ("ليلى", "رنا", "أحمد"))
    meal = giver.share()
    asked = first.claim(meal)
    assert _line(second, meal) == {"waiting": 0, "place": None, "until": None, "can_join": True}
    _wait(second, meal)
    ok(giver.act(asked, "decline"))
    (claim,) = second.get("/claims")["items"]
    assert claim["state"] == "awaiting_giver" and claim["pickup"] is None
    assert _told(second, "turn_ready")[0]["state"] == "awaiting_giver"
    assert len(_told(giver, "claim_awaiting")) == 2


def test_a_turn_nobody_noticed_is_no_broken_promise(world: World, travel) -> None:
    giver, first, second = (world.person(name) for name in ("ليلى", "رنا", "أحمد"))
    shop = giver.open_shop()["id"]
    gift = _sell(giver, shop, offer_type="free", price=None, original_price=None)
    held = first.claim(gift)
    _wait(second, gift)
    ok(first.act(held, "cancel"))
    travel(hours=3)
    with SessionLocal() as db:
        end_overdue_claims(db)
        missed = db.query(Claim).filter_by(claimant_id=second.id).one()
        assert missed.end_reason == "receiver_no_show" and missed.no_show_excused


# --- Who may stand there ------------------------------------------------------
def test_who_may_not_wait(world: World, scene) -> None:
    owner, shop, tray, *_ = scene
    first, second = world.person("رنا"), world.person("أحمد")
    refused(_wait(owner, tray), "OWN_LISTING")
    free = _sell(owner, shop, quantity=3)
    assert refused(_wait(second, free), "INVALID_STATE") == {"state": "active"}
    assert _line(second, free) is None, "nobody has to wait"
    brought = _sell(owner, shop, delivery={"fee": "10", "pickup": False})
    to = {"address": {"street": "شارع الياسمين"}, "phone": "0944123456"}
    ok(first.post("/claims", {"listing_id": brought["id"], "delivery": to}), 201)
    refused(_wait(second, brought), "VALIDATION_ERROR")
    assert _line(second, brought)["can_join"] is False


def test_a_line_has_an_end(world: World, scene, monkeypatch) -> None:
    owner, shop, tray, *_ = scene
    second, third = world.person("أحمد"), world.person("هدى")
    monkeypatch.setattr(waits, "MAX_WAITING", 1)
    monkeypatch.setattr(waits, "MAX_LINES", 1)
    other = _sell(owner, shop)
    world.person("سليم").claim(other)
    _wait(second, tray)
    assert refused(_wait(third, tray), "WAIT_FULL") == {"max": 1}
    assert refused(_wait(second, other), "WAIT_LIMIT") == {"max": 1}
    assert second.request("DELETE", f"/listings/{tray['id']}/wait").status_code == 204
    assert ok(_wait(third, tray), 201)["place"] == 1


def test_somebody_who_cannot_reserve_now_keeps_their_place(world: World, scene) -> None:
    owner, shop, tray, _, held = scene
    busy, patient = world.person("أحمد"), world.person("هدى")
    _wait(busy, tray)
    _wait(patient, tray)
    for _ in range(3):
        busy.claim(owner.sell(shop))
    ok(owner.act(held, "cancel", {"reason": "ما عاد بدها"}))
    assert patient.get("/claims")["items"][0]["listing"]["id"] == tray["id"]
    assert _line(busy, tray)["place"] == 1


def test_a_blocked_or_suspended_person_leaves_the_line(world: World, scene) -> None:
    owner, _, tray, *_ = scene
    second, third = world.person("أحمد"), world.person("هدى")
    _wait(second, tray)
    _wait(third, tray)
    talk = ok(second.post("/conversations", {"listing_id": tray["id"]}), 201)
    ok(owner.post("/blocks", {"conversation_id": talk["id"]}), 201)
    path = f"/admin/users/{third.id}/suspend"
    ok(world.admin().post(path, {"on": True, "reason": "فحص"}))
    assert owner.get(f"/listings/{tray['id']}/waits")["items"] == []


# --- Talking ------------------------------------------------------------------
def test_a_shop_sees_who_waits_and_writes_to_them(world: World, scene) -> None:
    owner, _, tray, *_ = scene
    second, third = world.person("أحمد"), world.person("هدى")
    _wait(second, tray)
    _wait(third, tray)
    path = f"/listings/{tray['id']}/waits"
    one, two = owner.get(path)["items"]
    assert (one["first_name"], one["place"], one["can_write"]) == ("أحمد", 1, True)
    assert (two["first_name"], two["conversation_id"]) == ("هدى", None)
    assert second.phone not in str(one)
    refused(second.request("GET", path), "FORBIDDEN")

    talk = ok(owner.post("/conversations", {"wait_id": one["id"]}), 201)
    assert (talk["role"], talk["with"]["name"], talk["can_send"]) == ("giver", "أحمد", True)
    words = {
        "client_id": "0192f0c1-2b3c-7d4e-8f00-112233445566",
        "content": "محجوزة للستة. إذا ما حدا إجا، إلك.",
    }
    ok(owner.post(f"/conversations/{talk['id']}/messages", words), 201)
    (theirs,) = second.get("/conversations")["items"]
    assert theirs["last_message"].startswith("محجوزة") and theirs["unread_count"] == 1
    assert owner.get(path)["items"][0]["conversation_id"] == talk["id"]
    refused(third.post("/conversations", {"wait_id": one["id"]}), "FORBIDDEN")


def test_a_home_does_not_write_to_people_it_has_not_agreed_to(world: World) -> None:
    giver, first, second = (world.person(name) for name in ("ليلى", "رنا", "أحمد"))
    meal = giver.share()
    first.claim(meal)
    _wait(second, meal)
    (one,) = giver.get(f"/listings/{meal['id']}/waits")["items"]
    assert one["can_write"] is False
    refused(giver.post("/conversations", {"wait_id": one["id"]}), "CHAT_NOT_OPEN")


# --- Finding it, and the end --------------------------------------------------
def test_reserved_offers_have_a_list_of_their_own(world: World, scene) -> None:
    tray = scene.tray
    second = world.person("أحمد")
    here = {"lat": 33.5138, "lng": 36.2765}
    assert second.get("/listings", **here)["items"] == []
    (held,) = second.get("/listings", **here, held=True)["items"]
    assert (held["id"], held["status"]) == (tray["id"], "reserved")
    assert held["distance_m"] is not None
    _wait(second, tray)
    (mine,) = second.get("/listings/waiting")["items"]
    assert (mine["listing"]["id"], mine["line"]["place"]) == (tray["id"], 1)


def test_the_line_ends_with_the_offer(world: World, scene) -> None:
    owner, _, tray, first, held = scene
    second = world.person("أحمد")
    _wait(second, tray)
    with SessionLocal() as db:
        assert waits.end_over(db) == 0
    ok(owner.finish(held, "attest"))
    ok(first.post(f"/claims/{held['id']}/confirm", {"agree": True}))
    with SessionLocal() as db:
        assert db.get_one(Listing, uuid.UUID(tray["id"])).status == "sold_out"
        assert waits.end_over(db) == 1
        assert db.query(Wait).count() == 0
    assert [n["title"] for n in _told(second, "turn_over")] == ["صينية بقلاوة"]


def test_withdrawing_does_not_pass_it_on(world: World, scene, travel) -> None:
    owner, _, tray, *_ = scene
    second = world.person("أحمد")
    _wait(second, tray)
    travel(hours=25)
    assert owner.request("DELETE", f"/listings/{tray['id']}").status_code == 204
    assert second.get("/claims")["items"] == []


def test_two_at_the_same_moment(world: World, scene) -> None:
    """A cancellation that serves the line, while the one who waits reserves something else."""
    owner, shop, tray, _, held = scene
    second = world.person("أحمد")
    _wait(second, tray)
    others = [owner.sell(shop) for _ in range(4)]
    with ThreadPoolExecutor(5) as pool:
        jobs = [
            pool.submit(second.post, "/claims", {"listing_id": one["id"]}) for one in others
        ] + [pool.submit(owner.act, held, "cancel", {"reason": "ما عاد بدها"})]
        codes = sorted(job.result().status_code for job in jobs)
    assert set(codes) <= {200, 201, 409}, codes
    live = [c for c in second.get("/claims")["items"] if c["state"] == "reserved"]
    assert len(live) <= 3, "one person holds three at most"
