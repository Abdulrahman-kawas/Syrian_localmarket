"""Administration: finding, judging, stopping, and leaving a trail of all of it."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import text

from app.db.session import engine
from tests.conftest import requires_db
from tests.world import ALEPPO, Person, World, event, number_now, offer, ok, refused, sakbeh

pytestmark = requires_db
WHY = {"reason": "شكوى من الجيران"}


def _types(person: Person) -> list[str]:
    return [n["type"] for n in person.get("/users/me/notices")["items"]]


def _collected(world: World, listing: dict[str, Any], giver: Person) -> Person:
    taker = world.person()
    claim = taker.claim(listing)
    ok(giver.act(claim, "accept"))
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    return taker


# --- Who may come in ----------------------------------------------------------
def test_every_admin_route_is_closed_to_others(world: World) -> None:
    from app.main import app

    routes = [
        (method, path)
        for path, methods in app.openapi()["paths"].items()
        if "/admin/" in path
        for method in methods
    ]
    assert len(routes) == 17
    person = world.person()
    for method, path in routes:
        real = path.removeprefix("/api/v1").replace("{action}", "hide")
        real = real.replace("{job_id}", "1")
        for name in ("listing_id", "user_id", "provider_id", "report_id"):
            real = real.replace(f"{{{name}}}", str(uuid.uuid4()))
        body = {"on": True, "kind": "food_clear", "status": "open", **WHY}
        params = {"q": "xx"}
        refused(person.request(method, real, json=body, params=params), "FORBIDDEN")
        refused(world.client.request(method, f"/api/v1{real}", json=body), "UNAUTHORIZED")


# --- Overview -----------------------------------------------------------------
def test_overview_counts(world: World, travel) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop(lat=ALEPPO[0], lng=ALEPPO[1])
    listing = owner.sell(shop["id"])
    bought = receiver.claim(listing)
    ok(owner.act(bought, "handover", event("attest")))
    world.person("هدى").claim(listing)
    world.person("ريم").claim(giver.share())
    reported = giver.share()
    ok(receiver.post(f"/listings/{reported['id']}/report", {"kind": "other"}), 201)
    admin = world.admin()
    ok(admin.post(f"/admin/listings/{reported['id']}/freeze", WHY))
    seen = admin.get("/admin/overview")
    places = {g["code"]: g for g in seen.pop("by_governorate")}
    assert len(places) == 14
    assert places["SY-HL"] == {"code": "SY-HL", "active": 1, "completed_7d": 1}
    assert places["SY-DI"] == {"code": "SY-DI", "active": 0, "completed_7d": 1}
    assert seen == {
        "listings_active": 1,
        "claims_open": 2,
        "awaiting_now": 1,
        "completed_today": 2,
        "completed_7d": 2,
        "by_method": {"qr": 0, "live_tap": 0, "live_type": 1, "pickup_code": 0, "attest": 1},
        "attest_unconfirmed": 1,
        "disputes_open": 0,
        "reports_open": 1,
        "listings_frozen": 1,
        "jobs_dead": 0,
        "worker_last_seen": None,
    }
    travel(days=8)
    later = admin.get("/admin/overview")
    assert (later["completed_today"], later["completed_7d"], later["listings_active"]) == (0, 0, 0)


# --- Search -------------------------------------------------------------------
def test_search_by_everything_people_read_out(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()
    owner = world.person("أحمد")
    shop = owner.open_shop(name="فرن الأندلس")
    admin = world.admin()

    def hits(q: str) -> set[tuple[str, str]]:
        found = admin.get("/admin/search", q=q)["hits"]
        assert all(set(h) == {"type", "id", "title", "subtitle"} for h in found)
        return {(h["type"], h["id"]) for h in found}

    assert hits(claim["record_no"].lower()) == {("claim", claim["id"])}
    local = "0" + receiver.phone.removeprefix("+963")
    assert hits(receiver.phone) == hits(local) == {("user", str(receiver.id))}
    assert ("user", str(owner.id)) in hits("احمد")
    assert ("user", str(giver.id)) in hits("ليلى تجر")
    assert hits("اندلس") == {("provider", shop["id"])}
    assert hits("مجدر") == set(), "nothing left on that offer, so it is not live"
    assert hits(listing["id"]) == {("listing", listing["id"])}
    assert hits(shop["id"]) == {("provider", shop["id"])}
    assert hits(str(giver.id)) == {("user", str(giver.id))}
    assert hits("' OR 1=1 --") == hits("%%") == set()


# --- Lists --------------------------------------------------------------------
def test_lists_with_filters_and_pages(world: World, travel) -> None:
    owner, admin = world.person("عبد الرحمن"), world.admin()
    shops = [owner.open_shop(name=f"فرن {n}") for n in range(5)]
    far = owner.open_shop(name="معمل حلب", kind="factory", lat=ALEPPO[0], lng=ALEPPO[1])
    seen: list[str] = []
    cursor = None
    while True:
        page = admin.get("/admin/providers", limit=4, cursor=cursor)
        seen += [p["id"] for p in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert seen == [far["id"], *(s["id"] for s in reversed(shops))]
    only = admin.get("/admin/providers", governorate="SY-HL", q="معمل", status="active")["items"]
    assert [(p["id"], p["status"], p["owner_id"]) for p in only] == [
        (far["id"], "active", str(owner.id))
    ]
    listing = owner.sell(far["id"])
    found = admin.get("/admin/listings", q="خبز", governorate="SY-HL", status="active")["items"]
    assert [(i["id"], i["live_claims"]) for i in found] == [(listing["id"], 0)]
    travel(days=1)
    assert admin.get("/admin/listings", status="active")["items"] == []
    assert len(admin.get("/admin/listings", status="expired")["items"]) == 1
    people = admin.get("/admin/users", q="عبد")["items"]
    assert [p["id"] for p in people] == [str(owner.id)] and people[0]["suspended"] is False
    refused(admin.request("GET", "/admin/listings?governorate=LB"), "VALIDATION_ERROR")


def test_one_provider_is_the_row_of_the_list(world: World) -> None:
    owner, giver, admin = world.person("عبد الرحمن"), world.person("ليلى"), world.admin()
    shop = owner.open_shop(phone="0944555666", phone_public=False)
    row = admin.get(f"/admin/providers/{shop['id']}")
    assert row == admin.get("/admin/providers")["items"][0]
    assert (row["status"], row["owner_id"]) == ("active", str(owner.id))
    assert row["phone"] == "+963944555666", "hidden from customers, not from administrators"
    ok(admin.post(f"/admin/providers/{shop['id']}/suspend", {"on": True, **WHY}))
    assert admin.get(f"/admin/providers/{shop['id']}")["status"] == "suspended"

    home = giver.share()["provider"]["id"]
    household = admin.get(f"/admin/providers/{home}")
    assert (household["kind"], household["name"]) == ("individual", None)
    assert household["owner_id"] == str(giver.id)
    refused(admin.request("GET", f"/admin/providers/{uuid.uuid4()}"), "NOT_FOUND")
    log = admin.get("/admin/audit")["items"]
    assert [(r["action"], r["target_type"], r["target_id"]) for r in log] == [
        ("provider_read", "provider", home),
        ("provider_read", "provider", shop["id"]),
        ("provider_suspend", "provider", shop["id"]),
        ("provider_read", "provider", shop["id"]),
    ]


def test_one_person_in_full(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    ok(receiver.act(claim, "report", {"kind": "behaviour"}), 201)
    admin = world.admin()
    detail = admin.get(f"/admin/users/{giver.id}")
    assert detail["phone"] == giver.phone and detail["email"]
    assert (detail["completed_handovers"], detail["completed_pickups"]) == (1, 0)
    assert (detail["reports_against"], detail["reports_by"], detail["no_shows_30d"]) == (1, 0, 0)
    assert [p["kind"] for p in detail["providers"]] == ["individual"]
    refused(admin.request("GET", f"/admin/users/{uuid.uuid4()}"), "NOT_FOUND")


# --- Reports ------------------------------------------------------------------
def test_working_through_reports(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    ok(receiver.act(claim, "report", {"kind": "smell", "note": "ريحته غريبة"}), 201)
    ok(receiver.act(claim, "report", {"kind": "behaviour"}), 201)
    admin = world.admin()
    both = admin.get("/admin/reports", status="open")["items"]
    assert [r["kind"] for r in both] == ["behaviour", "smell"]
    report = admin.get("/admin/reports", kind="smell")["items"][0]
    assert (report["note"], report["record_no"]) == ("ريحته غريبة", claim["record_no"])
    assert (report["listing_id"], report["listing_title"]) == (listing["id"], "مجدرة")
    assert report["reporter"]["phone"] == receiver.phone
    path = f"/admin/reports/{report['id']}"
    done = ok(admin.request("PATCH", path, json={"status": "resolved", "admin_note": "حكينا معها"}))
    assert (done["status"], done["admin_note"]) == ("resolved", "حكينا معها")
    assert len(admin.get("/admin/reports", status="open")["items"]) == 1
    missing = f"/admin/reports/{uuid.uuid4()}"
    refused(admin.request("PATCH", missing, json={"status": "open"}), "NOT_FOUND")


# --- Food safety --------------------------------------------------------------
def test_freeze_and_unfreeze(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()
    admin = world.admin()
    frozen = ok(admin.post(f"/admin/listings/{listing['id']}/freeze", WHY))
    assert frozen["status"] == "frozen"
    ended = receiver.see(claim)
    assert (ended["state"], ended["end_reason"]) == ("cancelled", "safety_freeze")
    assert ended["pickup"] is None
    assert "listing_frozen" in _types(giver)
    body = {"status": "active"}
    answer = giver.request("PATCH", f"/listings/{listing['id']}", json=body)
    assert refused(answer, "LISTING_CLOSED") == {"status": "frozen"}
    path = {"listing_id": listing["id"]}
    refused(world.person().post("/claims", path), "LISTING_CLOSED")
    back = ok(admin.post(f"/admin/listings/{listing['id']}/unfreeze", WHY))
    assert back["status"] == "active"
    events = [e["event"] for e in admin.get("/admin/trace", **path)["events"]]
    assert events[-3:] == ["cancelled", "frozen", "unfrozen"]
    refused(
        admin.post(f"/admin/listings/{listing['id']}/freeze", {"reason": ""}), "VALIDATION_ERROR"
    )


def test_a_withdrawn_offer_does_not_come_back_to_life(world: World) -> None:
    giver, admin = world.person("ليلى"), world.admin()
    listing = giver.share()
    ok(giver.request("DELETE", f"/listings/{listing['id']}"), 204)
    for action in ("freeze", "unfreeze", "unhide"):
        answer = ok(admin.post(f"/admin/listings/{listing['id']}/{action}", WHY))
        assert answer["status"] == "withdrawn"
    refused(admin.post(f"/admin/listings/{listing['id']}/hide", WHY), "INVALID_STATE")


def test_warn_then_clear_everybody_who_took_from_it(world: World, travel) -> None:
    giver, admin = world.person("ليلى"), world.admin()
    listing = giver.share(quantity=4)
    first, second = (_collected(world, listing, giver) for _ in range(2))
    bystander = world.person("بعيدة")
    claims = first.get("/claims", state="closed")["items"]
    ok(first.act(claims[0], "report", {"kind": "ill"}), 201)
    assert "food_hold" in _types(second) and "food_hold" not in _types(first)

    path = f"/admin/listings/{listing['id']}/notify-takers"
    warning = {"kind": "food_warning", "note_ar": "لا تاكلوا منه", "note_en": "Do not eat it"}
    assert ok(admin.post(path, warning)) == {"notified": 2}
    newest = second.get("/users/me/notices")["items"][0]
    assert newest["type"] == "food_warning"
    assert newest["data"] == {
        "listing_id": listing["id"],
        "title": "مجدرة",
        "note_ar": "لا تاكلوا منه",
        "note_en": "Do not eat it",
    }
    # Even after the week in which pickups count as recent, those told to wait hear the end.
    travel(days=9)
    assert ok(admin.post(path, {"kind": "food_clear"})) == {"notified": 2}
    assert _types(first)[0] == _types(second)[0] == "food_clear"
    assert _types(bystander) == []
    assert admin.get(f"/listings/{listing['id']}")["status"] == "expired", "no longer frozen"
    told = [
        e["detail"]
        for e in admin.get("/admin/trace", listing_id=listing["id"])["events"]
        if e["event"] == "takers_notified"
    ]
    assert [(t["kind"], t["people"]) for t in told] == [
        ("food_hold", 1),
        ("food_warning", 2),
        ("food_clear", 2),
    ]


# --- Moderation ---------------------------------------------------------------
def test_hide_and_unhide(world: World) -> None:
    giver, admin = world.person("ليلى"), world.admin()
    listing = giver.share()
    path = f"/listings/{listing['id']}"
    assert ok(admin.post(f"/admin{path}/hide", WHY))["status"] == "hidden"
    refused(world.client.get(f"/api/v1{path}"), "NOT_FOUND")
    assert world.client.get("/api/v1/listings").json()["items"] == []
    assert giver.get(path)["status"] == "hidden"
    refused(giver.request("PATCH", path, json={"status": "active"}), "LISTING_CLOSED")
    assert ok(admin.post(f"/admin{path}/unhide", WHY))["status"] == "active"
    ok(world.client.get(f"/api/v1{path}"))


# --- Suspending ---------------------------------------------------------------
def test_suspending_a_person_stops_everything_at_once(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    other = giver.share()
    kept_hidden = world.person("ريم")
    admin = world.admin()
    path = f"/admin/users/{giver.id}/suspend"
    row = ok(admin.post(path, {"on": True, **WHY}))
    assert row["suspended"] is True
    refused(giver.request("GET", "/users/me"), "UNAUTHORIZED")
    login = {"identifier": giver.phone, "password": "demo12345"}
    refused(world.client.post("/api/v1/auth/login", json=login), "ACCOUNT_SUSPENDED")
    ended = receiver.see(claim)
    assert (ended["state"], ended["end_reason"]) == ("cancelled", "admin_cancelled")
    assert "claim_cancelled" in _types(receiver)
    refused(kept_hidden.request("GET", f"/listings/{other['id']}"), "NOT_FOUND")
    trace = admin.get("/admin/trace", listing_id=other["id"])
    assert trace["chain_valid"] and trace["status"] == "hidden"

    ok(admin.post(path, {"on": False, **WHY}))
    refused(giver.request("GET", "/users/me"), "UNAUTHORIZED")  # the old session stays closed
    ok(world.client.post("/api/v1/auth/login", json=login))
    assert kept_hidden.get(f"/listings/{other['id']}")["status"] == "active"


def test_suspending_a_receiver_frees_the_portion(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()
    ok(world.admin().post(f"/admin/users/{receiver.id}/suspend", {"on": True, **WHY}))
    assert giver.see(claim)["state"] == "cancelled" and "claim_cancelled" in _types(giver)
    assert giver.get(f"/listings/{listing['id']}")["quantity_available"] == 1
    world.person().claim(listing)


def test_suspending_a_business(world: World) -> None:
    owner, customer, admin = world.person("عبد الرحمن"), world.person(), world.admin()
    shop, second = owner.open_shop(), owner.open_shop(name="فرن تاني")
    listings = [owner.sell(shop["id"]) for _ in range(3)]
    other = owner.sell(second["id"])
    claim = customer.claim(listings[0])
    ok(admin.post(f"/admin/listings/{listings[2]['id']}/hide", WHY))
    path = f"/admin/providers/{shop['id']}/suspend"
    assert ok(admin.post(path, {"on": True, **WHY}))["status"] == "suspended"
    assert customer.see(claim)["end_reason"] == "admin_cancelled"
    refused(owner.post("/listings", offer(shop["id"])), "FORBIDDEN")
    shown = {i["id"] for i in ok(world.client.get("/api/v1/listings"))["items"]}
    assert shown == {other["id"]}, "the owner's other shop goes on"
    refused(admin.post(f"/admin/listings/{listings[1]['id']}/unhide", WHY), "INVALID_STATE")
    ok(admin.post(path, {"on": False, **WHY}))
    shown = {i["id"] for i in ok(world.client.get("/api/v1/listings"))["items"]}
    assert shown == {
        other["id"],
        listings[0]["id"],
        listings[1]["id"],
    }, "what an administrator hid on purpose stays hidden"
    owner.sell(shop["id"])


def test_nobody_locks_themselves_out(world: World) -> None:
    admin = world.admin()
    refused(admin.post(f"/admin/users/{admin.id}/suspend", {"on": True, **WHY}), "FORBIDDEN")
    ok(admin.request("GET", "/admin/overview"))


# --- Machinery ----------------------------------------------------------------
def test_dead_jobs_can_be_tried_again(world: World) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO jobs (kind, payload, run_at, attempts, last_error, dead_at, created_at)"
                " VALUES ('push', '{}', now(), 8, 'expo answered 500', now(), now())"
            )
        )
    admin = world.admin()
    dead = admin.get("/admin/jobs")
    assert [(j["kind"], j["attempts"], j["last_error"]) for j in dead] == [
        ("push", 8, "expo answered 500")
    ]
    ok(admin.post(f"/admin/jobs/{dead[0]['id']}/retry"), 204)
    assert admin.get("/admin/jobs", state="dead") == []
    assert [j["attempts"] for j in admin.get("/admin/jobs", state="due")] == [0]
    refused(admin.post("/admin/jobs/999/retry"), "NOT_FOUND")


@pytest.mark.parametrize("limit", [2, 50])
def test_every_step_leaves_a_line(world: World, limit: int) -> None:
    giver, admin = world.person("ليلى"), world.admin()
    listing = ok(giver.post("/listings", sakbeh()), 201)
    admin.get("/admin/search", q="ليلى")
    admin.get("/admin/users", q="ليلى")
    admin.get(f"/admin/users/{giver.id}")
    ok(admin.post(f"/admin/listings/{listing['id']}/hide", WHY))
    ok(admin.post(f"/admin/users/{giver.id}/suspend", {"on": True, **WHY}))
    rows: list[dict[str, Any]] = []
    cursor = None
    while True:
        page = admin.get("/admin/audit", limit=limit, cursor=cursor)
        rows += page["items"]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert [(r["action"], r["target_id"], r["note"]) for r in rows] == [
        ("user_suspend", str(giver.id), WHY["reason"]),
        ("listing_hide", listing["id"], WHY["reason"]),
        ("user_read", str(giver.id), None),
        ("users_read", None, "ليلى"),
        ("search", None, "ليلى"),
    ]
    assert {r["admin_name"] for r in rows} == {"مدير تجربة"}
