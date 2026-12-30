"""Not at first, but in the end: businesses that were checked (contract 14.3)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text

from app import worker
from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.models import Listing, Provider
from app.services import verification
from tests.conftest import requires_db
from tests.world import Person, World, in_minutes, number_now, offer, ok, refused

pytestmark = requires_db
WHY = {"reason": "اللوحة مو نفس الاسم"}


def _provider(person: Person, provider_id: str) -> dict[str, Any]:
    shown: dict[str, Any] = person.get(f"/providers/{provider_id}")
    return shown


def _change(person: Person, path: str, **fields: Any) -> Any:
    return person.request("PATCH", path, json=fields)


def _ask(world: World, person: Person, provider_id: str) -> str:
    ok(_change(person, f"/providers/{provider_id}", phone=person.phone))
    body = {"provider_id": provider_id, "media_ids": [world.picture(person)]}
    asked: str = ok(person.post("/verifications", body), 201)["id"]
    return asked


def _decide(world: World, request_id: str, **answer: Any) -> Any:
    return world.admin().post(f"/admin/verifications/{request_id}/decide", answer)


@pytest.fixture
def shop(world: World) -> Iterator[tuple[Person, dict[str, Any]]]:
    owner = world.person("أحمد")
    yield owner, owner.open_shop()


# --- Item 32 ------------------------------------------------------------------
def test_past_its_date_a_business_finishes_but_offers_nothing_new(world: World, travel) -> None:
    owner, buyer = world.person("أحمد"), world.person()
    shop = owner.open_shop()
    due = datetime.fromisoformat(_provider(owner, shop["id"])["verify_by"])
    opened = datetime.fromisoformat(shop["member_since"])
    assert timedelta(days=30) <= due - opened + timedelta(seconds=1) < timedelta(days=30, seconds=2)

    travel(days=30, hours=-1)
    live = owner.sell(shop["id"], quantity=5, pickup_end=in_minutes(300))
    paused = owner.sell(shop["id"], title="كعك", pickup_end=in_minutes(300))
    ok(_change(owner, f"/listings/{paused['id']}", status="paused"))
    claim = buyer.claim(live, 2)
    travel(hours=2)

    late = {"provider_id": shop["id"], "verify_by": _provider(owner, shop["id"])["verify_by"]}
    path = f"/listings/{live['id']}"
    for answer in (
        owner.post("/listings", offer(shop["id"])),
        _change(owner, f"/listings/{paused['id']}", status="active"),
        _change(owner, f"/listings/{paused['id']}", quantity=30),
        _change(owner, path, pickup_end=in_minutes(400)),
        owner.request("PUT", f"{path}/stock", json={"quantity_available": 4}),
    ):
        assert refused(answer, "VERIFICATION_REQUIRED") == late
    # What is live runs to its end, and may get smaller.
    ok(_change(owner, path, description="طازة"))
    ok(owner.request("PUT", f"{path}/stock", json={"quantity_available": 2}))
    ok(owner.finish(claim, "live_type", number=number_now(claim)))
    other = world.person().claim(live)
    ok(owner.finish(other, "live_type", number=number_now(other)))

    # While a request waits, the date does not bite. A refusal brings it back.
    request = _ask(world, owner, shop["id"])
    assert _provider(owner, shop["id"])["verify_pending"] is True
    owner.sell(shop["id"], title="خبز صاج")
    ok(_decide(world, request, approve=False, **WHY))
    assert _provider(owner, shop["id"])["verify_pending"] is False
    refused(owner.post("/listings", offer(shop["id"])), "VERIFICATION_REQUIRED")

    ok(_decide(world, _ask(world, owner, shop["id"]), approve=True))
    owner.sell(shop["id"], title="خبز تنور")
    ok(_change(owner, f"/listings/{paused['id']}", status="active"))
    assert _provider(owner, shop["id"])["verify_by"] is None


def test_the_number_of_days_is_a_setting(world: World, travel, monkeypatch) -> None:
    owner = world.person("أحمد")
    shop = owner.open_shop()
    monkeypatch.setattr(settings, "business_verify_grace_days", 0)
    refused(owner.post("/listings", offer(shop["id"])), "VERIFICATION_REQUIRED")
    monkeypatch.setattr(settings, "business_verify_grace_days", -1)
    travel(days=3000)
    owner.sell(shop["id"])
    assert _provider(owner, shop["id"])["verify_by"] is None


def test_a_home_never_has_to_be_verified(world: World, travel, monkeypatch) -> None:
    monkeypatch.setattr(settings, "business_verify_grace_days", 0)
    layla = world.person("ليلى")
    layla.share()
    travel(days=400)
    home = layla.share()["provider"]["id"]
    assert _provider(layla, home)["verify_by"] is None


def test_only_insiders_see_the_date(world: World, shop) -> None:
    owner, place = shop
    reem = world.person("ريم")
    ok(owner.post(f"/providers/{place['id']}/members", {"email": reem.email}), 201)
    for insider in (owner, reem, world.admin()):
        shown = _provider(insider, place["id"])
        assert shown["verify_by"] and shown["verify_pending"] is False
    shown = _provider(world.person(), place["id"])
    assert (shown["verify_by"], shown["verify_pending"]) == (None, None)
    everybody = ok(world.look(f"/providers/{place['id']}"))
    assert (everybody["verify_by"], everybody["verify_pending"]) == (None, None)


# --- Asking -------------------------------------------------------------------
def test_what_a_request_needs(world: World, shop) -> None:
    owner, place = shop
    picture = world.picture(owner)
    body = {"provider_id": place["id"], "media_ids": [picture]}
    assert refused(owner.post("/verifications", body), "VALIDATION_ERROR")["field"] == "phone"
    ok(_change(owner, f"/providers/{place['id']}", phone="011 222 3344"))
    nothing = {"provider_id": place["id"]}
    assert refused(owner.post("/verifications", nothing), "VALIDATION_ERROR")["field"] == (
        "media_ids"
    )
    reem = world.person("ريم")
    ok(owner.post(f"/providers/{place['id']}/members", {"email": reem.email}), 201)
    refused(reem.post("/verifications", body), "FORBIDDEN")
    refused(world.person().post("/verifications", body), "FORBIDDEN")
    refused(reem.post("/verifications", {"media_ids": [world.picture(reem)]}), "VALIDATION_ERROR")
    home = reem.share()["provider"]["id"]
    refused(reem.post("/verifications", {"provider_id": home}), "VALIDATION_ERROR")

    asked = ok(
        owner.post("/verifications", {**body, "register_no": "س ت 1234", "note": "جنب الجامع"}),
        201,
    )
    assert (asked["state"], asked["reason"], asked["decided_at"]) == ("pending", None, None)
    refused(owner.post("/verifications", body), "ALREADY_PENDING")
    assert [r["id"] for r in owner.get("/verifications/mine")] == [asked["id"]]
    assert reem.get("/verifications/mine") == []

    row = world.admin().get("/admin/verifications")["items"][0]
    assert (row["register_no"], row["note"]) == ("س ت 1234", "جنب الجامع")
    assert [image["id"] for image in row["images"]] == [picture]
    assert row["provider"]["id"] == place["id"] and row["user"]["id"] == str(owner.id)


def test_two_requests_at_the_same_moment_become_one(world: World, shop) -> None:
    owner, place = shop
    ok(_change(owner, f"/providers/{place['id']}", phone=owner.phone))
    body = {"provider_id": place["id"], "media_ids": [world.picture(owner)]}
    start, codes = threading.Barrier(4), []

    def ask() -> None:
        start.wait()
        codes.append(owner.post("/verifications", body).status_code)

    threads = [threading.Thread(target=ask) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(codes) == [201, 409, 409, 409]


# --- Deciding -----------------------------------------------------------------
def test_deciding_tells_everybody_there_and_leaves_a_trail(world: World, shop) -> None:
    owner, place = shop
    reem = world.person("ريم")
    ok(owner.post(f"/providers/{place['id']}/members", {"email": reem.email}), 201)
    first = _ask(world, owner, place["id"])
    assert refused(_decide(world, first, approve=False), "VALIDATION_ERROR")["field"] == "reason"
    ok(_decide(world, first, approve=False, **WHY))
    for again in ({"approve": True}, {"approve": False, **WHY}):
        assert refused(_decide(world, first, **again), "INVALID_STATE") == {"state": "rejected"}
    assert _provider(owner, place["id"])["trust"]["verified"] is False

    row = ok(_decide(world, _ask(world, owner, place["id"]), approve=True))
    assert row["state"] == "verified" and row["provider"]["trust"]["verified"] is True
    refused(
        owner.post("/verifications", {"provider_id": place["id"], "media_ids": []}),
        "INVALID_STATE",
    )
    for person in (owner, reem):
        told = [
            (n["data"]["provider_id"], n["data"]["state"], n["data"].get("reason"))
            for n in person.get("/users/me/notices")["items"]
            if n["type"] == "verification_result"
        ]
        assert told == [
            (place["id"], "verified", None),
            (place["id"], "rejected", WHY["reason"]),
        ]
    actions = [row["action"] for row in world.admin().get("/admin/audit")["items"]]
    assert actions[:2] == ["verification_approve", "verification_refuse"]
    assert [r["state"] for r in owner.get("/verifications/mine")] == ["verified", "rejected"]


def test_the_oldest_request_is_answered_first(world: World) -> None:
    people = [world.person() for _ in range(5)]
    asked = [ok(person.post("/verifications", {}), 201)["id"] for person in people]
    admin, seen, cursor = world.admin(), [], None
    while True:
        page = admin.get("/admin/verifications", limit=2, cursor=cursor)
        seen += [row["id"] for row in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert seen == asked


# --- Item 33 ------------------------------------------------------------------
@pytest.mark.parametrize(
    ("fields", "keeps"),
    [
        ({"name": "فرن الشام"}, False),
        ({"kind": "restaurant"}, False),
        ({"lat": 33.5146, "lng": 36.2765}, True),  # 90 m
        ({"lat": 33.5158, "lng": 36.2765}, True),  # 220 m: it waits there, see below
        ({"name": "فرن الحي", "kind": "bakery"}, True),
        ({"phone": "011 222 3344", "address_note": "جنب الجامع"}, True),
    ],
)
def test_the_mark_belongs_to_what_was_checked(world: World, shop, fields, keeps) -> None:
    owner, place = shop
    bread = owner.sell(place["id"])
    world.approve(owner, place["id"])
    shown = ok(_change(owner, f"/providers/{place['id']}", **fields))
    assert shown["trust"]["verified"] is keeps
    card = owner.get(f"/listings/{bread['id']}")["provider"]
    assert card["verified"] is keeps
    only = {"lat": 33.5138, "lng": 36.2765, "verified": True}
    assert len(ok(world.look("/listings", params=only))["items"]) == int(keeps)
    if not keeps:
        due = datetime.fromisoformat(shown["verify_by"])
        now = datetime.fromisoformat(in_minutes(0))
        assert timedelta(days=13, hours=23) < due - now <= timedelta(days=14)


def test_moving_in_small_steps_is_moving_too(world: World, shop) -> None:
    """The second step leads too far from where the shop was checked: it has to be asked."""
    owner, place = shop
    world.approve(owner, place["id"])
    seen = []
    for step in (1, 2):
        moved = ok(
            _change(owner, f"/providers/{place['id']}", lat=33.5138 + step * 0.0007, lng=36.2765)
        )
        assert moved["trust"]["verified"] is True
        seen.append((round(moved["location"]["lat"], 6), moved["verify_pending"]))
    assert seen == [(33.5145, False), (33.5145, True)]


def test_a_new_name_gives_an_unverified_business_no_new_days(world: World, shop, travel) -> None:
    owner, place = shop
    before = _provider(owner, place["id"])["verify_by"]
    travel(days=20)
    assert ok(_change(owner, f"/providers/{place['id']}", name="آخر"))["verify_by"] == before


def test_taking_the_mark_away(world: World, shop, travel) -> None:
    owner, place = shop
    bread = owner.sell(place["id"])
    world.approve(owner, place["id"])
    admin = world.admin()
    shown = ok(admin.post(f"/admin/providers/{place['id']}/unverify", WHY))
    assert shown["trust"]["verified"] is False
    assert owner.get(f"/listings/{bread['id']}")["provider"]["verified"] is False
    notice = owner.get("/users/me/notices")["items"][0]
    assert (notice["type"], notice["data"]["state"]) == ("verification_result", "rejected")
    owner.sell(place["id"], title="كعك")
    travel(days=14, minutes=1)
    refused(owner.post("/listings", offer(place["id"])), "VERIFICATION_REQUIRED")


# --- People -------------------------------------------------------------------
def test_a_person_who_changes_their_name_loses_the_mark(world: World) -> None:
    layla = world.person("ليلى")
    listing = layla.share()
    row = world.approve(layla)
    assert row["provider"] is None and row["user"]["verified"] is True
    assert layla.get("/users/me")["verified"] is True
    path = f"/listings/{listing['id']}"
    assert ok(world.look(path))["trust"]["verified"] is True
    ok(_change(layla, "/users/me", first_name="ليلى", locale="en"))  # the same name
    assert layla.get("/users/me")["verified"] is True
    assert ok(_change(layla, "/users/me", last_name="غيرها"))["verified"] is False
    shown = ok(world.look(path))
    assert (shown["trust"]["verified"], shown["provider"]["verified"]) == (False, False)


def test_a_first_offer_after_the_check_carries_the_mark(world: World) -> None:
    layla = world.person("ليلى")
    world.approve(layla)
    assert layla.share()["provider"]["verified"] is True
    admin = world.admin()
    assert ok(admin.post(f"/admin/users/{layla.id}/unverify", WHY))["verified"] is False
    assert layla.get("/listings/mine")["items"][0]["provider"]["verified"] is False


# --- Reminders ----------------------------------------------------------------
def test_reminders_come_fourteen_seven_and_one_day_before(world: World, shop, travel) -> None:
    owner, place = shop

    def days_told() -> list[int]:
        with SessionLocal() as db:
            verification.remind(db)
        notices = owner.get("/users/me/notices")["items"]
        return [n["data"]["days_left"] for n in notices if n["type"] == "verify_reminder"]

    seen = []
    for days in (0, 15, 2, 0, 6, 0, 6, 0, 2, 5):
        travel(days=days)
        seen.append(days_told())
    #        day 0  15  17    17    23       23       29          29          31
    assert seen[:8] == [[], [], [13], [13], [7, 13], [7, 13], [1, 7, 13], [1, 7, 13]]
    assert seen[8:] == [[1, 7, 13]] * 2, "and nothing after the date"


def test_nobody_is_reminded_while_a_request_waits(world: World, shop, travel) -> None:
    owner, place = shop
    travel(days=20)
    request = _ask(world, owner, place["id"])
    with SessionLocal() as db:
        assert verification.remind(db) == 0
        ok(_decide(world, request, approve=True))
        assert verification.remind(db) == 0
        ok(world.admin().post(f"/admin/providers/{place['id']}/unverify", WHY))
        assert verification.remind(db) == 1, "fourteen new days"


def test_the_worker_reminds(monkeypatch) -> None:
    assert verification.remind in {duty for _, duty in worker.Worker()._duties}


# --- An offer posted at the very moment the mark changes ----------------------
def test_an_offer_with_an_outdated_mark_is_put_right(world: World, shop) -> None:
    owner, place = shop
    world.approve(owner, place["id"])
    owner.sell(place["id"])
    with engine.begin() as connection:
        connection.execute(text("UPDATE listings SET provider_checked = false"))
    with SessionLocal() as db:
        verification.catch_up(db, db.query(Provider).one())
        assert db.query(Listing).one().provider_checked is True


# --- Reports ------------------------------------------------------------------
def test_a_business_can_be_reported_as_fake_but_a_home_cannot(world: World, shop) -> None:
    owner, place = shop
    bread, meal = owner.sell(place["id"]), world.person("ليلى").share()
    samia = world.person()
    ok(samia.post(f"/listings/{bread['id']}/report", {"kind": "fake_business"}), 201)
    answer = samia.post(f"/listings/{meal['id']}/report", {"kind": "fake_business"})
    assert refused(answer, "VALIDATION_ERROR")["field"] == "kind"
    found = world.admin().get("/admin/reports", kind="fake_business")["items"]
    assert [report["listing_id"] for report in found] == [bread["id"]]
