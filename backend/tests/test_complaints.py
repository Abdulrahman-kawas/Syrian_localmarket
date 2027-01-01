"""Writing to the people behind the service (contract, section 21)."""

from __future__ import annotations

from typing import Any

from tests.conftest import requires_db
from tests.world import World, ok, refused

pytestmark = requires_db

NOTE = "الموقع بطيء عندي بالليل"


def _write(world: World, **body: Any) -> Any:
    return world.client.post("/api/v1/complaints", json={"kind": "complaint", "note": NOTE} | body)


def test_a_visitor_writes_and_an_administrator_answers(world: World) -> None:
    made = ok(_write(world, contact="sami@example.com"), 201)
    assert set(made) == {"id"}  # the answer repeats nothing
    admin = world.admin()
    (report,) = admin.get("/admin/reports", kind="complaint")["items"]
    assert (report["id"], report["note"], report["contact"]) == (
        made["id"],
        NOTE,
        "sami@example.com",
    )
    assert (report["reporter"], report["claim_id"], report["listing_id"]) == (None, None, None)
    path = f"/admin/reports/{made['id']}"
    done = ok(admin.request("PATCH", path, json={"status": "resolved", "admin_note": "انحلّت"}))
    assert (done["status"], done["admin_note"]) == ("resolved", "انحلّت")
    assert ok(admin.request("PATCH", path, json={"status": "dismissed"}))["status"] == "dismissed"


def test_a_member_is_known_without_saying_who(world: World) -> None:
    member = world.person()
    ok(member.post("/complaints", {"kind": "idea", "note": "زيدوا فلتر للهدايا"}), 201)
    (report,) = world.admin().get("/admin/reports", kind="idea")["items"]
    assert report["reporter"]["id"] == str(member.id)
    assert report["contact"] is None
    assert member.request("GET", "/admin/reports").status_code == 403


def test_what_is_refused(world: World) -> None:
    for body in (
        {"note": "  "},
        {"note": "ا" * 2001},
        {"kind": "ill"},
        {"contact": "x" * 121},
    ):
        answer = _write(world, **body)
        assert answer.status_code == 422, body
        refused(answer, "VALIDATION_ERROR")
