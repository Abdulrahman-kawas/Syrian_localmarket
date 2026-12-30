"""Conversations, the inbox, and keeping people apart."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest

from tests.conftest import requires_db
from tests.world import Person, World, number_now, ok, refused

pytestmark = requires_db


def _open(person: Person, **about: str) -> Any:
    return person.post("/conversations", about)


def _say(person: Person, talk: dict[str, Any], content: str, client_id: str | None = None) -> Any:
    body = {"client_id": client_id or str(uuid.uuid4()), "content": content}
    return person.post(f"/conversations/{talk['id']}/messages", body)


def _read(person: Person, talk: dict[str, Any], **params: Any) -> Any:
    return person.get(f"/conversations/{talk['id']}/messages", **params)


def _notices(person: Person) -> list[str]:
    return [n["type"] for n in person.get("/users/me/notices")["items"]]


@pytest.fixture
def shop_talk(world: World):
    """A customer asks a bakery with one employee."""
    owner, helper, customer = world.person("عبد الرحمن"), world.person("يوسف"), world.person()
    shop = owner.open_shop()
    ok(owner.post(f"/providers/{shop['id']}/members", {"email": helper.email}), 201)
    listing = owner.sell(shop["id"])
    talk = ok(_open(customer, listing_id=listing["id"]), 201)
    return owner, helper, customer, listing, talk


# --- Opening ------------------------------------------------------------------
def test_ask_a_business_before_buying(shop_talk) -> None:
    owner, helper, customer, listing, talk = shop_talk
    assert talk["with"] == {"name": "فرن الحي", "kind": "bakery"}
    assert (talk["role"], talk["claim_id"], talk["can_send"]) == ("receiver", None, True)
    assert (talk["last_message"], talk["unread_count"]) == (None, 0)
    assert ok(_open(customer, listing_id=listing["id"]))["id"] == talk["id"], "200, not 201"
    refused(_open(owner, listing_id=listing["id"]), "OWN_LISTING")

    ok(_say(customer, talk, "في كعك؟"), 201)
    for member in (owner, helper):
        seen = member.get("/conversations")["items"]
        assert [(c["with"]["name"], c["with"]["kind"]) for c in seen] == [("سامية", None)]
        assert (seen[0]["role"], seen[0]["last_message"]) == ("giver", "في كعك؟")
        assert seen[0]["unread_count"] == member.get("/users/me")["unread_messages"] == 1
        assert _notices(member) == ["message_new"]
    answer = ok(_say(helper, talk, "أكيد"), 201)
    assert (answer["mine"], answer["sender_name"]) == (True, "يوسف")
    newest = _read(customer, talk)["items"][0]
    assert (newest["mine"], newest["sender_name"], newest["content"]) == (
        False,
        "فرن الحي",
        "أكيد",
    )
    assert "يوسف" not in str(customer.get("/conversations")) + str(
        customer.get("/users/me/notices")
    )
    assert _read(owner, talk)["items"][0]["sender_name"] == "يوسف"


def test_a_household_only_after_it_accepted(world: World, travel) -> None:
    giver, receiver = world.person("ليلى"), world.person()
    listing = giver.share()
    refused(_open(receiver, listing_id=listing["id"]), "CHAT_NOT_OPEN")
    claim = receiver.claim(listing)
    for person in (giver, receiver):
        refused(_open(person, claim_id=claim["id"]), "CHAT_NOT_OPEN")
    ok(giver.act(claim, "accept"))
    talk = ok(_open(giver, claim_id=claim["id"]), 201)
    assert talk["with"] == {"name": "سامية", "kind": None}
    same = ok(_open(receiver, claim_id=claim["id"]))
    assert (same["id"], same["with"]) == (talk["id"], {"name": "ليلى", "kind": "individual"})
    assert receiver.see(claim)["conversation_id"] == talk["id"]
    ok(_say(receiver, talk, "أنا عالطريق"), 201)

    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    travel(hours=47)
    ok(_say(receiver, talk, "يسلمو إيديك"), 201)
    travel(hours=1, seconds=1)
    refused(_say(receiver, talk, "لسا هون؟"), "CHAT_NOT_OPEN")
    assert receiver.get("/conversations")["items"][0]["can_send"] is False
    assert len(_read(giver, talk)["items"]) == 2, "reading stays possible"


def test_a_new_claim_reopens_the_same_conversation(world: World, travel) -> None:
    giver, receiver, listing, claim = world.agreed()
    talk = ok(_open(receiver, claim_id=claim["id"]), 201)
    ok(receiver.act(claim, "cancel"))
    again = receiver.claim(listing)
    refused(_say(receiver, talk, "مرحبا"), "CHAT_NOT_OPEN")
    ok(giver.act(again, "accept"))
    ok(_say(receiver, talk, "مرحبا"), 201)
    assert ok(_open(receiver, claim_id=again["id"]))["claim_id"] == again["id"]


def test_strangers_and_nonsense(world: World, shop_talk) -> None:
    _, _, customer, listing, talk = shop_talk
    stranger = world.person("غريب")
    claim = customer.claim(listing)
    refused(_open(stranger, claim_id=claim["id"]), "FORBIDDEN")
    refused(stranger.request("GET", f"/conversations/{talk['id']}/messages"), "FORBIDDEN")
    refused(_say(stranger, talk, "شو عم تحكو؟"), "FORBIDDEN")
    refused(stranger.post(f"/conversations/{talk['id']}/read"), "FORBIDDEN")
    assert stranger.get("/conversations")["items"] == []
    refused(_open(customer, listing_id=str(uuid.uuid4())), "NOT_FOUND")
    refused(_open(customer), "VALIDATION_ERROR")
    refused(_open(customer, listing_id=listing["id"], claim_id=claim["id"]), "VALIDATION_ERROR")
    for content in ("", "   ", "x" * 1001):
        assert refused(_say(customer, talk, content), "VALIDATION_ERROR")["field"] == "content"
    refused(customer.request("GET", f"/conversations/{uuid.uuid4()}/messages"), "NOT_FOUND")


# --- Sending and reading ------------------------------------------------------
def test_sending_twice_is_one_message(shop_talk) -> None:
    _, _, customer, _, talk = shop_talk
    key = str(uuid.uuid4())
    first = ok(_say(customer, talk, "مرحبا", key), 201)
    with ThreadPoolExecutor(8) as pool:
        again = list(pool.map(lambda _: _say(customer, talk, "مرحبا", key), range(8)))
    assert {ok(a, 201)["id"] for a in again} == {first["id"]}
    assert len(_read(customer, talk)["items"]) == 1


def test_older_and_newer_pages(shop_talk) -> None:
    owner, _, customer, _, talk = shop_talk
    sent = [ok(_say(customer, talk, f"{n}"), 201)["id"] for n in range(7)]
    page = _read(owner, talk, limit=3)
    assert [m["content"] for m in page["items"]] == ["6", "5", "4"] and page["has_more"]
    older = _read(owner, talk, limit=3, cursor=page["next_cursor"])
    assert [m["content"] for m in older["items"]] == ["3", "2", "1"]
    newer = _read(owner, talk, after=sent[4])
    assert [m["content"] for m in newer["items"]] == ["6", "5"] and not newer["has_more"]
    assert _read(owner, talk, after=sent[6])["items"] == []


def test_messages_sent_at_once_are_all_delivered_in_order(shop_talk) -> None:
    owner, helper, customer, _, talk = shop_talk
    with ThreadPoolExecutor(12) as pool:
        jobs = [
            pool.submit(_say, person, talk, f"{n}")
            for n in range(12)
            for person in (owner, helper, customer)
        ]
        assert {job.result().status_code for job in jobs} == {201}
    seen: list[str] = []
    last = None
    while True:  # as a phone polls: always from the newest message it knows
        page = _read(customer, talk, limit=50, **({"after": last} if last else {}))
        if not page["items"]:
            break
        seen += [m["id"] for m in reversed(page["items"])]
        last = page["items"][0]["id"]
    assert len(seen) == 36 and seen == sorted(seen)


def test_reading_clears_the_badges_until_the_next_message(shop_talk) -> None:
    owner, helper, customer, _, talk = shop_talk
    for text in ("مرحبا", "في حدا؟", "ألو"):
        ok(_say(customer, talk, text), 201)
    assert _notices(owner) == ["message_new"], "one notice, not one per message"
    assert owner.get("/users/me")["unread_messages"] == 3
    ok(owner.post(f"/conversations/{talk['id']}/read"), 204)
    me = owner.get("/users/me")
    assert (me["unread_messages"], me["unread_notices"]) == (0, 0)
    assert helper.get("/users/me")["unread_messages"] == 3, "each has their own mark"
    ok(_say(customer, talk, "شكراً"), 201)
    me = owner.get("/users/me")
    assert (me["unread_messages"], me["unread_notices"]) == (1, 1)
    assert customer.get("/users/me")["unread_messages"] == 0


def test_conversations_newest_message_first(world: World, shop_talk) -> None:
    owner, _, customer, _, first = shop_talk
    talks = [first]
    for name in ("ريم", "هدى", "سمر"):
        listing_id = first["listing_id"]
        talks.append(ok(_open(world.person(name), listing_id=listing_id), 201))
    ok(_say(customer, first, "أنا أول وحدة"), 201)
    ids: list[str] = []
    cursor = None
    while True:
        page = owner.get("/conversations", limit=2, cursor=cursor)
        ids += [c["id"] for c in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert ids == [first["id"], talks[3]["id"], talks[2]["id"], talks[1]["id"]]


# --- The inbox ----------------------------------------------------------------
def test_notices_in_pages_and_read_up_to(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    first = receiver.get("/users/me/notices", limit=1)
    assert first["items"][0]["type"] == "handover_done" and first["has_more"]
    second = receiver.get("/users/me/notices", limit=1, cursor=first["next_cursor"])["items"][0]
    assert second["type"] == "claim_accepted" and second["data"]["claim_id"] == claim["id"]
    ok(receiver.post("/users/me/notices/read", {"up_to_id": second["id"]}), 204)
    assert [n["read"] for n in receiver.get("/users/me/notices")["items"]] == [False, True]
    assert receiver.get("/users/me")["unread_notices"] == 1
    assert giver.get("/users/me")["unread_notices"] >= 1, "only my own are marked"


# --- Blocks -------------------------------------------------------------------
def test_blocking_a_neighbour_works_both_ways(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    talk = ok(_open(giver, claim_id=claim["id"]), 201)
    block = ok(giver.post("/blocks", {"claim_id": claim["id"]}), 201)
    assert ok(giver.post("/blocks", {"claim_id": claim["id"]}), 201) == block
    assert [b["first_name"] for b in giver.get("/blocks")] == ["سامية"]
    assert receiver.get("/blocks") == []
    for person in (giver, receiver):
        refused(_say(person, talk, "؟"), "BLOCKED")
        assert person.get("/conversations")["items"][0]["can_send"] is False
    theirs, mine = receiver.share(), giver.share()
    refused(giver.post("/claims", {"listing_id": theirs["id"]}), "BLOCKED")
    refused(receiver.post("/claims", {"listing_id": mine["id"]}), "BLOCKED")
    assert receiver.get(f"/listings/{mine['id']}")["claim_block"]["code"] == "BLOCKED"
    refused(receiver.request("DELETE", f"/blocks/{block['id']}"), "NOT_FOUND")
    ok(giver.request("DELETE", f"/blocks/{block['id']}"), 204)
    ok(_say(receiver, talk, "رجعنا أصحاب"), 201)
    refused(receiver.post("/claims", {"listing_id": mine["id"]}), "FREE_LIMIT")


def test_blocking_a_business_and_being_turned_away(world: World, shop_talk) -> None:
    owner, helper, customer, listing, talk = shop_talk
    block = ok(customer.post("/blocks", {"conversation_id": talk["id"]}), 201)
    assert [b["first_name"] for b in customer.get("/blocks")] == ["فرن الحي"]
    refused(_say(owner, talk, "عنا عرض"), "BLOCKED")
    refused(customer.post("/claims", {"listing_id": listing["id"]}), "BLOCKED")
    home = owner.share()
    assert (
        customer.get("/listings", lat=33.51, lng=36.27)["items"][0]["id"] == home["id"]
    ), "the shop is blocked, not the private person behind it"
    ok(customer.request("DELETE", f"/blocks/{block['id']}"), 204)
    ok(helper.post("/blocks", {"conversation_id": talk["id"]}), 201)
    assert [b["first_name"] for b in helper.get("/blocks")] == ["سامية"]
    refused(customer.post("/claims", {"listing_id": listing["id"]}), "BLOCKED")
    shown = [c["id"] for c in helper.get("/listings", lat=33.51, lng=36.27)["items"]]
    assert listing["id"] in shown, "staff still see their own shop"


def test_blocks_need_something_in_common(world: World, shop_talk) -> None:
    talk = shop_talk[4]
    stranger = world.person("غريب")
    refused(stranger.post("/blocks", {"conversation_id": talk["id"]}), "FORBIDDEN")
    refused(stranger.post("/blocks", {"claim_id": str(uuid.uuid4())}), "NOT_FOUND")
    refused(stranger.post("/blocks", {}), "VALIDATION_ERROR")
