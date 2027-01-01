"""Shops somebody likes, and how they hear of a new offer there (contract, section 29)."""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import live
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import AlertSettings, Follow, Job, Notice, ShopNews
from app.services import alerts, jobs
from app.services.notices import notify
from app.worker import Worker
from tests.conftest import requires_db
from tests.test_live import page_of
from tests.world import ALEPPO, Person, World, ok, refused

pytestmark = requires_db

HOME = {"lat": 33.5138, "lng": 36.2765}


def _work() -> int:
    """What the worker does once a second."""
    with SessionLocal() as db:
        taken = jobs.lease(db, 50)
    for job in taken:
        jobs.run(job)
    return len(taken)


def _like(person: Person, shop: str) -> Any:
    return person.request("PUT", f"/users/me/alerts/shops/{shop}")


def _set(person: Person, **what: Any) -> Any:
    return ok(person.request("PATCH", "/users/me/alerts", json=what))


def _told(person: Person) -> list[dict[str, Any]]:
    """The newest first."""
    items = person.get("/users/me/notices")["items"]
    return [n["data"] for n in items if n["type"] == "shop_news"]


@pytest.fixture
def shop(world: World) -> tuple[Person, str]:
    owner = world.person("كريم")
    return owner, owner.open_shop(name="فرن النور")["id"]


# --- The way it is meant ------------------------------------------------------
def test_the_first_offer_is_told_at_once_and_the_others_together(world: World, shop, travel):
    owner, bakery = shop
    ahmad, other = world.person("أحمد"), world.person("هدى")
    chosen = ok(_like(ahmad, bakery))
    assert [(one["id"], one["within"]) for one in chosen["shops"]] == [(bakery, True)]
    first = owner.sell(bakery, title="خبز")
    assert _work() == 1
    assert _told(ahmad) == [
        {
            "provider_id": bakery,
            "listing_id": first["id"],
            "name": "فرن النور",
            "title": "خبز",
            "count": 1,
        }
    ]
    assert ahmad.get("/users/me")["unread_notices"] == 1
    assert _told(other) == [], "only who asked for it"

    travel(minutes=5)
    owner.sell(bakery, title="كعك")
    last = owner.sell(bakery, title="معمول")
    assert _work() == 0 and len(_told(ahmad)) == 1, "a quarter of an hour of peace"
    travel(minutes=11)
    assert _work() == 1
    newest = _told(ahmad)[0]
    assert (newest["listing_id"], newest["title"], newest["count"]) == (last["id"], "معمول", 2)
    assert len(_told(ahmad)) == 2 and _work() == 0

    travel(hours=3)
    owner.sell(bakery, title="خبز")
    assert _work() == 1 and len(_told(ahmad)) == 3, "after a long silence at once again"


def test_only_within_the_distance(world: World, shop) -> None:
    owner, bakery = shop
    near, far, anywhere = (world.person(name) for name in ("أحمد", "هدى", "سليم"))
    for person in (near, far, anywhere):
        ok(_like(person, bakery))
    _set(near, point={"lat": 33.53, "lng": 36.30}, km=5)
    found = _set(far, point={"lat": ALEPPO[0], "lng": ALEPPO[1]}, km=40)
    assert found["shops"][0]["within"] is False
    assert 300_000 < found["shops"][0]["distance_m"] < 320_000
    owner.sell(bakery)
    _work()
    assert [len(_told(person)) for person in (near, far, anywhere)] == [1, 0, 1]
    # They come closer, and hear of the next one.
    found = _set(far, point=HOME)
    assert found["shops"][0]["within"] is True
    assert found["shops"][0]["distance_m"] <= 100  # the point is only kept roughly
    assert _set(near, km=1)["shops"][0]["within"] is False


def test_the_border_is_the_same_on_the_page_and_in_the_notice(world: World, shop) -> None:
    owner, bakery = shop
    people = []
    for step in range(8):  # around 10 km, in steps of about 110 m
        person = world.person("أحمد")
        ok(_like(person, bakery))
        set_ = _set(person, point={"lat": 33.5998 + step * 0.001, "lng": 36.2765}, km=10)
        people.append((person, set_["shops"][0]["within"]))
    owner.sell(bakery)
    _work()
    assert [bool(_told(person)) for person, _ in people] == [near for _, near in people]
    assert {near for _, near in people} == {True, False}


def test_the_switch(world: World, shop) -> None:
    owner, bakery = shop
    ahmad = world.person("أحمد")
    assert ahmad.get("/users/me/alerts") == {
        "on": True,
        "km": 10,
        "point": None,
        "shops": [],
        "max_shops": 50,
    }
    ok(_like(ahmad, bakery))
    assert _set(ahmad, on=False)["on"] is False
    owner.sell(bakery)
    _work()
    assert _told(ahmad) == []
    found = _set(ahmad, on=True)
    assert found["on"] and [one["id"] for one in found["shops"]] == [bakery], "nothing was lost"


def test_no_more_of_this_shop(world: World, shop) -> None:
    owner, bakery = shop
    ahmad = world.person("أحمد")
    ok(_like(ahmad, bakery))
    assert ok(_like(ahmad, bakery))["shops"][0]["name"] == "فرن النور", "twice changes nothing"
    gone = ok(ahmad.request("DELETE", f"/users/me/alerts/shops/{bakery}"))
    assert gone["shops"] == []
    ok(ahmad.request("DELETE", f"/users/me/alerts/shops/{bakery}"))
    owner.sell(bakery)
    assert _work() == 0


def test_an_offer_that_is_gone_again_is_not_told(world: World, shop, travel) -> None:
    owner, bakery = shop
    ahmad = world.person("أحمد")
    ok(_like(ahmad, bakery))
    owner.sell(bakery)
    _work()
    gone, stays = owner.sell(bakery, title="كعك"), owner.sell(bakery, title="معمول")
    ok(owner.request("DELETE", f"/listings/{gone['id']}"), 204)
    travel(minutes=16)
    _work()
    newest = _told(ahmad)[0]
    assert (newest["listing_id"], newest["count"]) == (stays["id"], 1)


# --- Who and what it is not for -----------------------------------------------
def test_never_a_home_and_never_the_own_shop(world: World, shop) -> None:
    owner, bakery = shop
    giver, ahmad = world.person("ليلى"), world.person("أحمد")
    home = giver.share()["provider"]["id"]
    assert refused(_like(ahmad, home), "VALIDATION_ERROR")["field"] == "provider_id"
    refused(_like(owner, bakery), "VALIDATION_ERROR")
    refused(_like(ahmad, str(uuid.uuid4())), "NOT_FOUND")
    giver.share()
    assert _work() == 0


def test_not_across_a_block(world: World, shop) -> None:
    owner, bakery = shop
    ahmad = world.person("أحمد")
    ok(_like(ahmad, bakery))
    claim = ahmad.claim(owner.sell(bakery))
    _work()
    before = len(_told(ahmad))
    block = ok(owner.post("/blocks", {"claim_id": claim["id"]}), 201)
    assert ahmad.get("/users/me/alerts")["shops"] == []
    refused(_like(ahmad, bakery), "BLOCKED")
    owner.sell(bakery)
    _work()
    assert len(_told(ahmad)) == before
    ok(owner.request("DELETE", f"/blocks/{block['id']}"), 204)
    ok(_like(ahmad, bakery))


def test_a_suspended_shop_is_silent(world: World, shop) -> None:
    owner, bakery = shop
    ahmad, admin = world.person("أحمد"), world.admin()
    ok(_like(ahmad, bakery))
    owner.sell(bakery)
    why = {"on": True, "reason": "تجربة"}
    ok(admin.post(f"/admin/providers/{bakery}/suspend", why))
    _work()
    assert _told(ahmad) == [] and ahmad.get("/users/me/alerts")["shops"] == []
    refused(_like(world.person("هدى"), bakery), "NOT_FOUND")


def test_as_many_shops_as_allowed(world: World, monkeypatch) -> None:
    monkeypatch.setattr(alerts, "MAX_SHOPS", 2)
    ahmad = world.person("أحمد")
    first, second, third = (
        world.person("كريم").open_shop(name=name)["id"] for name in ("فرن", "ملحمة", "بقالية")
    )
    ok(_like(ahmad, first))
    ok(_like(ahmad, second))
    assert refused(_like(ahmad, third), "FOLLOW_LIMIT") == {"max": 2}
    ok(_like(ahmad, second))


@pytest.mark.parametrize(
    "what",
    [
        {"km": 0},
        {"km": 41},
        {"km": None},
        {"on": None},
        {"point": {"lat": 33.5}},
        {"point": {"lat": 91, "lng": 36}},
    ],
)
def test_what_cannot_be_set(world: World, what) -> None:
    refused(world.person().request("PATCH", "/users/me/alerts", json=what), "VALIDATION_ERROR")


def test_the_point_is_in_syria_rounded_and_goes_with_the_account(world: World, shop) -> None:
    _, bakery = shop
    ahmad = world.person("أحمد")
    beirut = {"point": {"lat": 33.89, "lng": 35.5}}
    refused(ahmad.request("PATCH", "/users/me/alerts", json=beirut), "COUNTRY_NOT_SUPPORTED")
    ok(_like(ahmad, bakery))
    found = _set(ahmad, point={"lat": 33.513807, "lng": 36.276528})
    assert found["point"] == {"lat": 33.514, "lng": 36.277}
    assert _set(ahmad, point=None)["shops"][0]["distance_m"] is None
    _set(ahmad, point=HOME)
    ok(ahmad.request("DELETE", "/users/me", json={"password": "demo12345"}), 204)
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Follow)) == 0
        assert db.scalar(select(func.count()).select_from(AlertSettings)) == 0


def test_a_shop_whose_owner_leaves_is_forgotten(world: World, shop) -> None:
    owner, bakery = shop
    ahmad = world.person("أحمد")
    ok(_like(ahmad, bakery))
    owner.sell(bakery)
    ok(owner.request("DELETE", "/users/me", json={"password": "demo12345"}), 204)
    _work()
    assert _told(ahmad) == [] and ahmad.get("/users/me/alerts")["shops"] == []
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(ShopNews)) == 0


# --- Many, and when something breaks ------------------------------------------
def test_a_job_that_stops_halfway_tells_everybody_once(world: World, shop, monkeypatch) -> None:
    owner, bakery = shop
    people = [world.person("أحمد") for _ in range(5)]
    for person in people:
        ok(_like(person, bakery))
    monkeypatch.setattr(alerts, "_CHUNK", 2)
    real, calls = notify, []

    def breaks(*args: Any, **data: Any) -> None:
        calls.append(1)
        if len(calls) == 2:
            raise OSError("the lights went out")
        real(*args, **data)

    monkeypatch.setattr(alerts, "notify", breaks)
    owner.sell(bakery)
    _work()
    assert sum(len(_told(person)) for person in people) == 2
    with SessionLocal() as db:
        job = db.scalars(select(Job)).one()
        job.run_at = job.created_at
        db.commit()
    _work()
    assert [len(_told(person)) for person in people] == [1] * 5
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Job)) == 0


def test_a_lost_job_silences_nobody_for_long(world: World, shop, travel) -> None:
    owner, bakery = shop
    ahmad = world.person("أحمد")
    ok(_like(ahmad, bakery))
    owner.sell(bakery)
    with SessionLocal() as db:
        db.delete(db.scalars(select(Job)).one())
        db.commit()
    owner.sell(bakery)
    assert _work() == 0
    travel(minutes=61)
    owner.sell(bakery)
    assert _work() == 1 and _told(ahmad)[0]["count"] == 3


# --- On an open page ----------------------------------------------------------
@pytest.fixture
def client(clean_tables) -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as running:
        hub = live.current()
        assert hub and running.portal
        assert running.portal.call(hub.heard_the_bus, 5)
        yield running


def test_an_open_page_hears_it_at_once(world: World, shop) -> None:
    owner, bakery = shop
    ahmad, other = world.person("أحمد"), world.person("هدى")
    ok(_like(ahmad, bakery))
    with page_of(ahmad) as mine, page_of(other) as not_mine:
        listing = owner.sell(bakery, title="خبز")
        _work()
        heard = mine.hear("notice")["notice"]
        assert heard["type"] == "shop_news" and heard["created_at"]
        assert heard["data"]["listing_id"] == listing["id"]
        assert not_mine.quiet()
        # Everything else for the inbox comes the same way.
        ahmad.claim(listing)
        with page_of(owner) as shops:
            ahmad.claim(owner.sell(bakery, title="كعك"))
            assert shops.hear("notice")["notice"]["type"] == "claim_new"


def test_what_was_taken_back_is_not_told(world: World, shop) -> None:
    ahmad = world.person("أحمد")
    with page_of(ahmad) as mine, SessionLocal() as db:
        notify(db, [ahmad.id], "wait_new", title="خبز")
        db.rollback()
        db.commit()
        assert mine.quiet()
        notify(db, [ahmad.id], "wait_new", title="كعك")
        db.commit()
        assert mine.hear("notice")["notice"]["data"] == {"title": "كعك"}


def test_the_worker_is_heard_from_a_process_without_lines(world: World, shop, monkeypatch) -> None:
    owner, bakery = shop
    ahmad = world.person("أحمد")
    ok(_like(ahmad, bakery))
    monkeypatch.setattr(settings, "email_provider", "none")
    with page_of(ahmad) as mine:
        hub, worker = live.current(), Worker()
        monkeypatch.setattr("app.live.hub._current", None)
        alone = threading.Thread(target=worker.run)
        alone.start()
        try:
            owner.sell(bakery)
            assert mine.hear("notice", 10)["notice"]["type"] == "shop_news"
        finally:
            worker.stopping.set()
            alone.join(timeout=10)
            monkeypatch.setattr("app.live.hub._current", hub)
    with SessionLocal() as db:
        until = time.monotonic() + 5
        while db.scalar(select(func.count()).select_from(Notice)) != 1:
            assert time.monotonic() < until
            time.sleep(0.05)
