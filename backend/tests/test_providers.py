"""Businesses, their staff, and what customers see of them."""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.conftest import requires_db
from tests.world import World, number_now, ok, refused

pytestmark = requires_db


def test_open_a_business(world: World) -> None:
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop(
        name="فرن الياسمين",
        lat=36.2012,
        lng=37.1612,
        address_note="جنب الساعة",
        phone="021 555 1234",
    )
    assert (shop["governorate"], shop["my_role"]) == ("SY-HL", "owner")
    assert shop["location"] == {"lat": 36.2012, "lng": 37.1612, "exact": True}
    assert shop["address_note"] == "جنب الساعة" and shop["handovers_count"] == 0
    seen = ok(world.look(f"/providers/{shop['id']}"))
    assert seen["phone"] == shop["phone"] == "+963215551234"
    assert seen["my_role"] is None and seen["area"]["name_ar"]
    me = owner.get("/users/me")["providers"]
    assert me == [
        {
            "id": shop["id"],
            "name": "فرن الياسمين",
            "kind": "bakery",
            "role": "owner",
            "chat_open": True,
        }
    ]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"kind": "individual"}, "kind"),
        ({"kind": "phones"}, "kind"),
        ({"name": ""}, "name"),
        ({"phone": "12"}, "phone"),
        ({"lat": 200}, "lat"),
        ({"photo_media_id": str(uuid.uuid4())}, "photo_media_id"),
    ],
)
def test_businesses_that_make_no_sense(world: World, changes, field) -> None:
    body = {"name": "فرن", "kind": "bakery", "lat": 33.5, "lng": 36.3, **changes}
    answer = world.person().post("/providers", body)
    details = refused(answer, "VALIDATION_ERROR")
    assert details["field"].startswith(field)


def test_only_in_syria(world: World) -> None:
    body = {"name": "فرن", "kind": "bakery", "lat": 33.8938, "lng": 35.5018}
    details = refused(world.person().post("/providers", body), "COUNTRY_NOT_SUPPORTED")
    assert details["country_code"] == "LB"


def test_a_hidden_phone_is_for_the_staff(world: World) -> None:
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop(phone="0944555666", phone_public=False)
    listing = owner.sell(shop["id"])
    assert owner.get(f"/providers/{shop['id']}")["phone"] == "+963944555666"
    assert world.person().get(f"/providers/{shop['id']}")["phone"] is None
    assert world.person().get(f"/listings/{listing['id']}")["phone"] is None
    ok(owner.request("PATCH", f"/providers/{shop['id']}", json={"phone_public": True}))
    assert world.person().get(f"/listings/{listing['id']}")["phone"] == "+963944555666"
    claim = world.person().claim(listing)
    assert claim["counterparty"]["phone"] == "+963944555666"
    assert claim["counterparty"]["first_name"] is None, "a business has no first name"


def test_moving_a_business_moves_its_offers(world: World) -> None:
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop()
    listing = owner.sell(shop["id"])
    path = f"/providers/{shop['id']}"
    moved = ok(
        owner.request("PATCH", path, json={"lat": 36.2012, "lng": 37.1612, "name": "فرن جديد"})
    )
    assert moved["governorate"] == "SY-HL"
    seen = owner.get(f"/listings/{listing['id']}")
    assert (seen["governorate"], seen["provider"]["name"]) == ("SY-HL", "فرن جديد")
    assert seen["location"]["lat"] == 36.2012
    near = ok(world.look("/listings", params={"lat": 36.2012, "lng": 37.1612}))
    assert [i["distance_m"] for i in near["items"]] == [0]
    found = ok(world.look("/listings", params={"q": "جديد", "governorate": "SY-HL"}))
    assert len(found["items"]) == 1
    assert refused(owner.request("PATCH", path, json={"lat": 36}), "VALIDATION_ERROR")
    assert refused(owner.request("PATCH", path, json={"name": None}), "VALIDATION_ERROR")


# --- Staff --------------------------------------------------------------------
def test_staff_hand_over_under_their_own_name(world: World) -> None:
    owner, helper = world.person("عبد الرحمن"), world.person("يوسف")
    shop = owner.open_shop()
    path = f"/providers/{shop['id']}/members"
    member = ok(owner.post(path, {"email": helper.email}), 201)
    assert (member["user_id"], member["role"]) == (str(helper.id), "staff")
    ok(owner.post(path, {"email": helper.email}), 201)
    assert [m["role"] for m in helper.get(path)] == ["owner", "staff"]

    listing = helper.sell(shop["id"])
    customer = world.person()
    claim = customer.claim(listing)
    done = ok(helper.finish(claim, "live_type", number=number_now(claim)))
    assert done["handover"]["handed_by_name"] == "يوسف تجربة"
    seen = customer.see(claim)
    assert seen["handover"]["handed_by_name"] is None and "يوسف" not in str(seen)
    trace = world.admin().get("/admin/trace", claim_id=claim["id"])
    handed = trace["events"][-1]
    assert handed["giver"]["user_id"] == str(helper.id)
    assert handed["provider"]["name"] == "فرن الحي"
    assert helper.get("/users/me")["completed_handovers"] == 1
    assert owner.get("/users/me")["completed_handovers"] == 0

    waiting = world.person().claim(listing)
    ok(owner.request("DELETE", f"{path}/{helper.id}"), 204)
    refused(helper.finish(waiting, "live_type", number=number_now(waiting)), "FORBIDDEN")
    refused(helper.request("GET", path), "FORBIDDEN")


def test_what_staff_and_strangers_may_not_do(world: World) -> None:
    owner, helper, stranger = world.person(), world.person("يوسف"), world.person("غريب")
    shop = owner.open_shop()
    path = f"/providers/{shop['id']}"
    ok(owner.post(path + "/members", {"email": helper.email}), 201)
    for person in (helper, stranger):
        refused(person.request("PATCH", path, json={"name": "إلي"}), "FORBIDDEN")
        refused(person.post(path + "/members", {"email": stranger.email}), "FORBIDDEN")
        refused(person.request("DELETE", f"{path}/members/{helper.id}"), "FORBIDDEN")
    refused(stranger.request("GET", path + "/members"), "FORBIDDEN")
    refused(owner.request("DELETE", f"{path}/members/{owner.id}"), "FORBIDDEN")
    refused(owner.post(path + "/members", {"phone": "0999999998"}), "NOT_FOUND")
    refused(owner.request("DELETE", f"{path}/members/{stranger.id}"), "NOT_FOUND")
    refused(helper.post("/claims", {"listing_id": owner.sell(shop["id"])["id"]}), "OWN_LISTING")


def test_a_household_is_not_a_business(world: World) -> None:
    giver = world.person("ليلى")
    home = giver.share()["provider"]["id"]
    seen = ok(world.look(f"/providers/{home}"))
    assert (seen["name"], seen["phone"], seen["address_note"]) == (None, None, None)
    assert seen["location"]["exact"] is False
    refused(giver.request("PATCH", f"/providers/{home}", json={"name": "بيت"}), "FORBIDDEN")
    refused(giver.post(f"/providers/{home}/members", {"email": giver.email}), "FORBIDDEN")


def test_editing_a_shop_while_it_hands_over_never_deadlocks(world: World) -> None:
    """Both take the offer before the business. The other way round, this test hangs."""
    owner = world.person("عبد الرحمن")
    shop = owner.open_shop()
    listing = owner.sell(shop["id"], quantity=40)
    claims = [world.person().claim(listing) for _ in range(12)]
    gate = threading.Barrier(24)

    def hand(claim) -> int:
        gate.wait()
        return int(owner.finish(claim, "live_type", number=number_now(claim)).status_code)

    def rename(turn: int) -> int:
        gate.wait()
        body = {"name": f"فرن {turn}"}
        return int(owner.request("PATCH", f"/providers/{shop['id']}", json=body).status_code)

    with ThreadPoolExecutor(24) as pool:
        handed = [pool.submit(hand, claim) for claim in claims]
        renamed = [pool.submit(rename, turn) for turn in range(12)]
        assert {f.result() for f in handed + renamed} == {200}
    assert owner.get(f"/providers/{shop['id']}")["handovers_count"] == 12
