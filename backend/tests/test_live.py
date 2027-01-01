"""Messages that arrive at once, and a chat that can be closed (contract, section 28)."""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import anyio
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import live
from app.core import security
from app.core.config import settings
from app.live import hub as hub_module
from tests.conftest import requires_db
from tests.world import Person, World, ok, refused

pytestmark = requires_db


@pytest.fixture
def client(clean_tables) -> Iterator[TestClient]:
    """With the start and the end of the server, so that there are lines."""
    from app.main import app

    with TestClient(app) as running:
        hub = live.current()
        assert hub and running.portal
        assert running.portal.call(hub.heard_the_bus, 5)
        yield running


class Page:
    """An open page of somebody."""

    def __init__(self, socket: Any) -> None:
        self.socket = socket

    def say(self, **what: Any) -> None:
        self.socket.send_json(what)

    def hear(self, kind: str, seconds: float = 5) -> dict[str, Any]:
        """The next word of this kind. Others before it are skipped."""
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            word = self._next(until - time.monotonic())
            if word["type"] == kind:
                return word
        raise AssertionError(f"no {kind!r}")

    def _next(self, seconds: float) -> dict[str, Any]:
        async def one() -> Any:
            with anyio.fail_after(seconds):
                return await self.socket._send_rx.receive()  # noqa: SLF001 - has no time limit

        message = self.socket.portal.call(one)
        self.socket._raise_on_close(message)  # noqa: SLF001
        word: dict[str, Any] = json.loads(message["text"])
        return word

    def quiet(self, seconds: float = 0.4, *, but: str = "") -> bool:
        """Nothing comes, except perhaps one kind."""
        try:
            while self._next(seconds)["type"] == but:
                pass
        except TimeoutError:
            return True
        return False

    def look_at(self, talk: dict[str, Any]) -> dict[str, Any]:
        self.say(type="open", conversation_id=talk["id"])
        return self.hear("open")


@contextmanager
def page_of(person: Person) -> Iterator[Page]:
    token = security.create_access_token(person.id, person.session_id)
    with person.client.websocket_connect("/api/v1/live") as socket:
        page = Page(socket)
        page.say(type="hello", token=token)
        page.hear("ready")
        yield page


def _say(person: Person, talk: dict[str, Any], content: str) -> Any:
    body = {"client_id": str(uuid.uuid4()), "content": content}
    return person.post(f"/conversations/{talk['id']}/messages", body)


def _thread(person: Person, talk: dict[str, Any]) -> Any:
    return person.get(f"/conversations/{talk['id']}/messages")


@pytest.fixture
def shop_talk(world: World):
    owner, helper, customer = world.person("عبد الرحمن"), world.person("يوسف"), world.person()
    shop = owner.open_shop()
    ok(owner.post(f"/providers/{shop['id']}/members", {"email": helper.email}), 201)
    listing = owner.sell(shop["id"])
    talk = ok(customer.post("/conversations", {"listing_id": listing["id"]}), 201)
    return owner, helper, customer, listing, talk


@pytest.fixture
def quick(monkeypatch):
    """Who is here is written down at once, and who left is gone at once."""
    monkeypatch.setattr(hub_module, "_TICK_S", 0.05)
    monkeypatch.setattr(hub_module, "_GRACE_S", 0.1)


# --- Messages -----------------------------------------------------------------
def test_a_message_reaches_everybody_it_concerns_at_once(world: World, shop_talk) -> None:
    owner, helper, customer, listing, talk = shop_talk
    with (
        page_of(customer) as buyer,
        page_of(owner) as shop,
        page_of(helper) as counter,
        page_of(world.person("غريب")) as stranger,
    ):
        sent = ok(_say(customer, talk, 'في "كعك" اليوم؟\n🥖'), 201)
        for page in (shop, counter):
            word = page.hear("message")
            assert (word["conversation_id"], word["title"]) == (talk["id"], listing["title"])
            assert word["message"] == {**sent, "mine": False}
            assert word["message"] in _thread(owner, talk)["items"], "the same as when asked"
        assert buyer.hear("message")["message"] == sent, "my other open page has it, too"

        ok(_say(helper, talk, "أكيد"), 201)
        answer = buyer.hear("message")["message"]
        assert (answer["mine"], answer["sender_name"]) == (False, "فرن الحي")
        assert shop.hear("message")["message"]["sender_name"] == "يوسف"
        assert stranger.quiet()


def test_the_longest_message_fits(shop_talk) -> None:
    owner, _, customer, _, talk = shop_talk
    with page_of(owner) as shop:
        text = ('🥖"\\' * 334)[:1000]
        ok(_say(customer, talk, text), 201)
        assert shop.hear("message")["message"]["content"] == text


def test_what_is_too_long_for_the_bus_is_fetched(shop_talk, monkeypatch) -> None:
    owner, _, customer, _, talk = shop_talk
    monkeypatch.setattr("app.live.bus._LONGEST", 600)
    with page_of(owner) as shop:
        ok(_say(customer, talk, "ا" * 400), 201)
        shop.hear("refresh")
    assert _thread(owner, talk)["items"][0]["content"] == "ا" * 400


# --- Read, typing, here -------------------------------------------------------
def test_the_writer_sees_that_it_was_read(shop_talk) -> None:
    owner, helper, customer, _, talk = shop_talk
    first, second = (ok(_say(customer, talk, text), 201)["id"] for text in ("مرحبا", "في حدا؟"))
    assert _thread(customer, talk)["read_to"] is None
    with page_of(customer) as buyer, page_of(owner) as shop:
        buyer.look_at(talk)
        shop.look_at(talk)
        ok(helper.post(f"/conversations/{talk['id']}/read"), 204)
        assert buyer.hear("read") == {
            "type": "read",
            "conversation_id": talk["id"],
            "read_to": second,
        }
        ok(helper.post(f"/conversations/{talk['id']}/read"), 204)
        assert buyer.quiet(but="online"), "nothing new was read"
        assert shop.quiet(but="online"), "only the other side is told"
    third = ok(_say(customer, talk, "ألو"), 201)["id"]
    assert first < second < third
    assert _thread(customer, talk)["read_to"] == second
    assert _thread(owner, talk)["read_to"] is None
    ok(_say(owner, talk, "أهلين"), 201)
    ok(customer.post(f"/conversations/{talk['id']}/read"), 204)
    assert _thread(owner, talk)["read_to"] == _thread(owner, talk)["items"][0]["id"]


def test_typing_and_being_here(shop_talk, quick) -> None:
    owner, helper, customer, _, talk = shop_talk
    with page_of(customer) as buyer:
        assert buyer.look_at(talk)["online"] is False
        with page_of(owner) as shop, page_of(helper) as counter:
            assert buyer.hear("online")["online"] is True
            assert shop.look_at(talk)["online"] is True
            assert buyer.quiet(), "a second person of the shop changes nothing"
            shop.say(type="typing")
            assert buyer.hear("typing")["conversation_id"] == talk["id"]
            shop.say(type="typing")
            assert buyer.quiet(), "not for every letter"
            counter.say(type="typing")
            assert buyer.quiet(), "has not opened this conversation"
            buyer.say(type="typing")
            shop.hear("typing")
        assert buyer.hear("online")["online"] is False
        with page_of(owner):
            assert buyer.hear("online")["online"] is True
            buyer.say(type="leave")
            buyer.say(type="ping")
            buyer.hear("pong")
        assert buyer.quiet(), "looks at no conversation any more"


def test_a_short_gap_is_not_an_absence(shop_talk, quick, monkeypatch) -> None:
    owner, _, customer, _, talk = shop_talk
    monkeypatch.setattr(hub_module, "_GRACE_S", 1.0)
    with page_of(customer) as buyer:
        buyer.look_at(talk)
        with page_of(owner):
            assert buyer.hear("online")["online"] is True
        for _ in range(3):
            with page_of(owner):
                assert buyer.quiet(0.2)
        assert buyer.quiet(0.5), "not at once"
        assert buyer.hear("online")["online"] is False


def test_nobody_else_looks_into_a_conversation(world: World, shop_talk) -> None:
    owner, _, customer, _, talk = shop_talk
    with page_of(world.person("غريب")) as stranger, page_of(customer) as buyer:
        buyer.look_at(talk)
        for number in (talk["id"], str(uuid.uuid4()), "nonsense", None):
            stranger.say(type="open", conversation_id=number)
            assert stranger.hear("refused")["conversation_id"] == number
        stranger.say(type="typing")
        ok(_say(owner, talk, "أهلين"), 201)
        assert stranger.quiet()
        buyer.hear("message")


def test_a_block_ends_it_at_once(shop_talk, quick) -> None:
    owner, _, customer, _, talk = shop_talk
    with page_of(customer) as buyer, page_of(owner) as shop:
        shop.look_at(talk)
        buyer.look_at(talk)
        ok(customer.post("/blocks", {"conversation_id": talk["id"]}), 201)
        shop.hear("refresh")
        assert shop.look_at(talk)["online"] is False
        shop.say(type="typing")
        buyer.hear("refresh")
        assert buyer.quiet(but="online")


# --- Who may have a line ------------------------------------------------------
def _cut_with(client: TestClient, *words: Any) -> int:
    with client.websocket_connect("/api/v1/live") as socket:
        for word in words:
            socket.send_text(word) if isinstance(word, str) else socket.send_json(word)
        with pytest.raises(WebSocketDisconnect) as cut:
            while True:
                socket.receive_text()
    return cut.value.code


def test_only_with_a_good_sign_in(world: World, client: TestClient, monkeypatch) -> None:
    somebody = world.person()
    good = security.create_access_token(somebody.id, somebody.session_id)
    for bad in ("", "x.y.z", good[:-3] + "abc"):
        assert _cut_with(client, {"type": "hello", "token": bad}) == 4401
    assert _cut_with(client, "nonsense") == 4429
    assert _cut_with(client, {"token": "x" * 5000}) == 4429
    monkeypatch.setattr("app.api.live._HELLO_S", 0.1)
    assert _cut_with(client) == 1013, "nobody waits for a silent one"


def test_signing_out_cuts_the_line(shop_talk, monkeypatch) -> None:
    from app.db.session import SessionLocal
    from app.services import accounts

    monkeypatch.setattr(hub_module, "_TICK_S", 0.05)
    monkeypatch.setattr(hub_module, "_ROUND_S", 0.2)
    owner, _, customer, _, _ = shop_talk
    with page_of(owner) as shop, page_of(customer) as buyer:
        with SessionLocal() as db:
            accounts.revoke_sessions(db, owner.id)
            db.commit()
        with pytest.raises(WebSocketDisconnect) as cut:
            shop.hear("never")
        assert cut.value.code == 4401
        buyer.say(type="ping")
        buyer.hear("pong")


def test_a_full_server_and_too_many_words(shop_talk, client: TestClient, monkeypatch) -> None:
    owner = shop_talk[0]
    with page_of(owner) as shop:
        monkeypatch.setattr(settings, "live_connections", 1)
        assert _cut_with(client) == 1013
        monkeypatch.setattr(settings, "live_connections", 10)
        with pytest.raises(WebSocketDisconnect) as cut:
            for _ in range(40):
                shop.say(type="ping")
            shop.hear("never")
        assert cut.value.code == 4429
    hub = live.current()
    assert hub and hub.held == 0


def test_a_phone_that_does_not_listen_loses_its_line() -> None:
    async def run() -> None:
        line = hub_module.Line(user_id="a", session_id=uuid.uuid4())
        for _ in range(200):
            line.say(type="message")
        assert line.cut and line.out.qsize() == 1, "nothing piles up"
        assert line.out.get_nowait() == hub_module.TOO_SLOW

    anyio.run(run)


def test_without_lines_everything_else_works(world: World, monkeypatch) -> None:
    """A server with LIVE_CONNECTIONS=0, and the one of all other tests."""
    from app.main import app

    monkeypatch.setattr(settings, "live_connections", 0)
    with TestClient(app) as plain:
        assert _cut_with(plain) == 1013
        somewhere = World(plain)
        owner, customer = somewhere.person("عبد الرحمن"), somewhere.person()
        listing = owner.sell(owner.open_shop()["id"])
        talk = ok(customer.post("/conversations", {"listing_id": listing["id"]}), 201)
        ok(_say(customer, talk, "مرحبا"), 201)
        assert _thread(owner, talk)["items"][0]["content"] == "مرحبا"


def test_the_bus_comes_back(shop_talk) -> None:
    """The database restarts: everybody looks anew, and then it goes on."""
    from sqlalchemy import text

    from app.db.session import engine

    owner, _, customer, _, talk = shop_talk
    with page_of(owner) as shop:
        with engine.begin() as db:
            cut = text(
                "SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity"
                " WHERE datname = current_database() AND query LIKE '%lamma_live%'"
                " AND pid <> pg_backend_pid()"
            )
            assert db.scalar(cut) == 1
        ok(_say(customer, talk, "وصلت؟"), 201)
        shop.hear("refresh", 10)
        ok(_say(customer, talk, "وهي؟"), 201)
        while shop.hear("message")["message"]["content"] != "وهي؟":
            pass


def test_on_a_real_server(clean_tables, caplog) -> None:
    """Pages that are closed, lost or cut leave no error behind."""
    import socket as sockets
    import threading

    import uvicorn
    from websockets.exceptions import ConnectionClosed
    from websockets.sync.client import connect

    from app.main import app

    somebody = World(TestClient(app)).person()
    token = security.create_access_token(somebody.id, somebody.session_id)
    with sockets.socket() as door:
        door.bind(("127.0.0.1", 0))
        config = uvicorn.Config(app, log_config=None, access_log=False)
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, args=([door],), daemon=True)
        thread.start()
        until = time.monotonic() + 10
        while not server.started and time.monotonic() < until:
            time.sleep(0.05)
        address = f"ws://127.0.0.1:{door.getsockname()[1]}/api/v1/live"
        hello = json.dumps({"type": "hello", "token": token})

        def page() -> Any:
            opened = connect(address, open_timeout=10)
            opened.send(hello)
            assert json.loads(opened.recv(10)) == {"type": "ready"}
            return opened

        polite, lost, rude = page(), page(), page()
        polite.close()
        lost.socket.close()
        rude.send("nonsense")
        with pytest.raises(ConnectionClosed) as cut:
            rude.recv(10)
        assert cut.value.rcvd and cut.value.rcvd.code == 4429
        left = page()
        until = time.monotonic() + 5
        while (hub := live.current()) and hub.held > 1 and time.monotonic() < until:
            time.sleep(0.05)
        assert hub and hub.held == 1
        server.should_exit = True
        with pytest.raises(ConnectionClosed) as stop:
            left.recv(10)
        assert stop.value.rcvd and stop.value.rcvd.code == 1012, "come back in a moment"
        thread.join(15)
        assert not thread.is_alive()
    assert [r.getMessage() for r in caplog.records if r.levelname == "ERROR"] == []


# --- Opening and closing the chat ---------------------------------------------
def _switch(person: Person, on: bool, shop: str | None = None) -> Any:
    path = f"/providers/{shop}" if shop else "/users/me"
    return ok(person.request("PATCH", path, json={"chat_open": on}))


def test_a_shop_closes_its_chat(world: World, shop_talk) -> None:
    owner, helper, customer, listing, talk = shop_talk
    shop = listing["provider"]["id"]
    assert owner.get("/users/me")["providers"][0]["chat_open"] is True
    refused(helper.request("PATCH", f"/providers/{shop}", json={"chat_open": False}), "FORBIDDEN")
    with page_of(customer) as buyer:
        buyer.look_at(talk)
        assert _switch(owner, False, shop)["chat_open"] is False
        buyer.hear("refresh")
        assert buyer.look_at(talk)["online"] is False
        _switch(owner, True, shop)
        buyer.hear("refresh")
        _switch(owner, False, shop)
    assert refused(_say(customer, talk, "مرحبا"), "CHAT_CLOSED") == {"by": "them"}
    assert refused(_say(helper, talk, "مرحبا"), "CHAT_CLOSED") == {"by": "me"}
    newcomer = world.person("ريم")
    about = {"listing_id": listing["id"]}
    assert refused(newcomer.post("/conversations", about), "CHAT_CLOSED") == {"by": "them"}
    for person, by in ((customer, "them"), (owner, "me")):
        seen = person.get("/conversations")["items"][0]
        assert (seen["can_send"], seen["closed_by"]) == (False, by)
        thread = _thread(person, talk)
        assert (thread["can_send"], thread["closed_by"]) == (False, by)
    assert customer.get(f"/providers/{shop}")["chat_open"] is None, "only its people see it"

    customer.claim(listing)
    assert _thread(customer, talk)["can_send"] is True, "something is reserved now"
    ok(_say(customer, talk, "إيمت بقدر إجي؟"), 201)
    ok(_say(owner, talk, "بعد ساعة"), 201)
    _switch(owner, True, shop)
    ok(newcomer.post("/conversations", about), 201)


def test_a_person_closes_theirs(shop_talk, quick) -> None:
    owner, _, customer, _, talk = shop_talk
    assert customer.get("/users/me")["chat_open"] is True
    with page_of(owner) as shop, page_of(customer):
        assert shop.look_at(talk)["online"] or shop.hear("online")["online"]
        _switch(customer, False)
        shop.hear("refresh")
        assert shop.look_at(talk)["online"] is False
    assert refused(_say(owner, talk, "عنا عرض"), "CHAT_CLOSED") == {"by": "them"}
    assert refused(_say(customer, talk, "مرحبا"), "CHAT_CLOSED") == {"by": "me"}
    ok(owner.request("PATCH", "/users/me", json={"chat_open": False}))
    _switch(customer, True)
    ok(_say(customer, talk, "مرحبا"), 201), "the switch of a person is not that of their shop"


def test_a_home_with_something_reserved_stays_open(world: World) -> None:
    giver, receiver, _, claim = world.agreed()
    talk = ok(receiver.post("/conversations", {"claim_id": claim["id"]}), 201)
    _switch(giver, False)
    ok(_say(receiver, talk, "أنا عالطريق"), 201)
    with page_of(receiver) as coming, page_of(giver) as home:
        assert coming.look_at(talk)["online"] is False, "closed is not shown as here"
        home.look_at(talk)
        home.say(type="typing")
        coming.hear("typing")
    ok(receiver.act(claim, "cancel"))
    assert refused(_say(receiver, talk, "؟"), "CHAT_CLOSED") == {"by": "them"}
