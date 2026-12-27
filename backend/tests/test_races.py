"""Many people at the same moment, over real HTTP and real locks."""

from __future__ import annotations

import threading
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from sqlalchemy import text

from app.db.session import engine
from tests.conftest import requires_db
from tests.world import World, event, number_now, ok

pytestmark = requires_db


def _together(calls: list[Any]) -> list[Any]:
    """Run every call from its own thread, all released at once."""
    gate = threading.Barrier(len(calls))

    def run(call):
        gate.wait()
        return call()

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))


def _outcomes(answers) -> Counter[str]:
    return Counter("ok" if a.status_code == 201 else a.json()["error"]["code"] for a in answers)


@pytest.mark.parametrize("portions", [1, 12])
def test_64_people_and_few_portions(world: World, portions: int) -> None:
    giver = world.person("ليلى")
    listing = giver.share(quantity=min(portions, 10))
    if portions == 12:  # a home may offer ten; a business may offer twelve
        with engine.begin() as connection:
            connection.execute(text("UPDATE listings SET qty_total = 12"))
    people = [world.person() for _ in range(64)]
    answers = _together(
        [lambda p=p: p.post("/claims", {"listing_id": listing["id"]}) for p in people]
    )
    assert _outcomes(answers) == {"ok": portions, "ALREADY_TAKEN": 64 - portions}
    with engine.connect() as connection:
        units = connection.scalars(text("SELECT unit_no FROM claims ORDER BY unit_no")).all()
        assert units == list(range(1, portions + 1))
        assert connection.scalar(text("SELECT qty_reserved FROM listings")) == portions
    assert world.admin().get("/admin/trace", listing_id=listing["id"])["chain_valid"]


def test_one_person_pressing_everywhere_gets_one_free_meal(world: World) -> None:
    listings = [world.person("معطي").share() for _ in range(8)]
    greedy = world.person()
    answers = _together(
        [lambda li=li: greedy.post("/claims", {"listing_id": li["id"]}) for li in listings]
    )
    assert _outcomes(answers) == {"ok": 1, "FREE_LIMIT": 7}


def test_the_same_request_sent_ten_times_is_one_claim(world: World) -> None:
    listing = world.person("ليلى").share(quantity=5)
    person, key = world.person(), str(uuid.uuid4())
    body = {"listing_id": listing["id"]}
    answers = _together([lambda: person.post("/claims", body, key=key) for _ in range(10)])
    assert {a.status_code for a in answers} == {201}
    assert len({a.json()["id"] for a in answers}) == 1


def test_two_phones_finishing_one_claim(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    number = number_now(claim)
    calls = [
        lambda: giver.act(claim, "handover", event("live_type", number=number)) for _ in range(6)
    ] + [lambda: receiver.act(claim, "handover", event("attest")) for _ in range(6)]
    answers = _together(calls)
    good = [a for a in answers if a.status_code == 200]
    assert len(good) == 1
    assert {a.json()["error"]["code"] for a in answers if a.status_code != 200} == {
        "ALREADY_COMPLETED"
    }
    assert ok(giver.request("GET", f"/claims/{claim['id']}"))["state"] == "completed"
    with engine.connect() as connection:
        row = connection.execute(text("SELECT qty_reserved, qty_handed FROM listings")).one()
        assert tuple(row) == (0, 1)
