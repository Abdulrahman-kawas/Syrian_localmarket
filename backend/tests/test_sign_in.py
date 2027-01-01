"""Google and codes by e-mail (contract 18.1, items 58, 59 and 62).

Google is played by a small web server with keys that this file makes itself.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import http.server
import json
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import clock, google_id, proof
from app.core.config import settings
from app.db.session import engine
from app.main import app
from tests.conftest import requires_db
from tests.world import World, ok, refused

pytestmark = requires_db

LAYLA = "layla.halabi@example.com"
NAMES = {"first_name": "ليلى", "last_name": "الحلبي"}


def _rsa() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


KEYS = {"first": _rsa(), "second": _rsa()}


class _Google:
    """Publishes the keys named in ``shown`` and counts how often it was asked."""

    def __init__(self) -> None:
        self.shown = ["first"]
        self.asked = 0
        self.cache_control = "public, max-age=20000, must-revalidate, no-transform"
        self.status = 200
        google = self

        class Answer(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                google.asked += 1
                body = json.dumps({"keys": [google.public(kid) for kid in google.shown]}).encode()
                self.send_response(google.status)
                self.send_header("Cache-Control", google.cache_control)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_: Any) -> None:
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answer)
        self.url = f"http://127.0.0.1:{self._server.server_port}/certs"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @staticmethod
    def public(kid: str) -> dict[str, Any]:
        key = jwt.algorithms.RSAAlgorithm.to_jwk(KEYS[kid].public_key(), as_dict=True)
        return {**key, "kid": kid, "alg": "RS256", "use": "sig"}

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def google(monkeypatch) -> Iterator[_Google]:
    pretended = _Google()
    monkeypatch.setattr(google_id, "KEYS_URL", pretended.url)
    google_id.keys.clear()
    yield pretended
    google_id.keys.clear()
    pretended.close()


def _said(email: str = "layla@gmail.com", sub: str = "100", **changes: Any) -> dict[str, Any]:
    now = int(clock.utcnow().timestamp())
    base = {
        "iss": "https://accounts.google.com",
        "aud": "website.example",
        "azp": "website.example",
        "sub": sub,
        "email": email,
        "email_verified": True,
        "given_name": "Layla",
        "family_name": "Halabi",
        "iat": now - 5,
        "exp": now + 3600,
    }
    said = {**base, **changes}
    return {key: value for key, value in said.items() if value is not ...}


def _credential(*args: Any, key: str = "first", **changes: Any) -> str:
    return jwt.encode(_said(*args, **changes), KEYS[key], "RS256", headers={"kid": key})


def _google(client, credential: str, **more: Any) -> Any:
    return client.post("/api/v1/auth/google", json={"credential": credential, **more})


def _from(network: str) -> dict[str, str]:
    return {"X-Forwarded-For": network} if network else {}


def _start(client, email: str = LAYLA, *, at: str = "") -> Any:
    return client.post("/api/v1/auth/email/start", json={"email": email}, headers=_from(at))


def _verify(client, code: str, email: str = LAYLA, *, at: str = "", **more: Any) -> Any:
    body = {"email": email, "code": code, **more}
    return client.post("/api/v1/auth/email/verify", json=body, headers=_from(at))


def _rows(sql: str, **params: Any) -> list[Any]:
    with engine.begin() as connection:
        found = connection.execute(text(sql), params)
        return list(found.all()) if found.returns_rows else []


def _codes() -> list[str]:
    """The digits of every code that was made, the newest first."""
    rows = _rows("SELECT id FROM sign_in_codes ORDER BY id DESC")
    return [proof.account_code(row.id) for row in rows]


def _wrong() -> str:
    right = _codes()
    return next(digits for digits in map(str, range(111111, 111999)) if digits not in right)


def _by_code(client, email: str = LAYLA, **more: Any) -> Any:
    ok(_start(client, email), 202)
    return _verify(client, _codes()[0], email, **more)


@pytest.fixture
def networks(monkeypatch) -> None:
    """Believe X-Forwarded-For, so that one test client can stand in several networks."""
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)


# --- One account per address (item 58) ----------------------------------------
def test_code_and_google_open_the_same_account(client, google) -> None:
    me = ok(_by_code(client, "layla@gmail.com", **NAMES))["user"]
    assert (me["email"], me["email_verified"], me["phone"]) == ("layla@gmail.com", True, None)
    assert (me["first_name"], me["last_name"], me["role"]) == ("ليلى", "الحلبي", "user")
    assert ok(_google(client, _credential()))["user"] == me, "found by its address, same names"
    moved = ok(_google(client, _credential("layla.new@example.com", hd="example.com")))["user"]
    assert moved == me, "a known sub decides, whatever its address is by now"


def test_google_first_then_a_code(client, google) -> None:
    details = refused(_google(client, _credential()), "NAME_NEEDED")
    assert details == {"first_name": "Layla", "last_name": "Halabi"}
    assert _rows("SELECT id FROM users") == []
    first = ok(_google(client, _credential(), **NAMES, locale="en"))["user"]
    assert (first["first_name"], first["locale"]) == ("ليلى", "en")
    assert ok(_by_code(client, "Layla@GMAIL.com"))["user"]["id"] == first["id"]


@pytest.mark.parametrize(
    "written", ["L.a.y.l.a@gmail.com", "layla+food@gmail.com", "LAYLA@googlemail.com"]
)
def test_one_mailbox_at_google_however_it_is_written(client, google, written: str) -> None:
    first = ok(_google(client, _credential(), **NAMES))["user"]
    assert ok(_by_code(client, written))["user"]["id"] == first["id"]
    [code] = _rows("SELECT target FROM sign_in_codes")
    assert code.target == written, "the code goes to the address as it was typed"


def test_dots_count_everywhere_else(client) -> None:
    first = ok(_by_code(client, "lay.la@example.com", **NAMES))["user"]
    other = ok(_by_code(client, "layla@example.com", **NAMES))["user"]
    assert first["id"] != other["id"]
    assert first["email"] == "lay.la@example.com"


def test_a_second_google_account_does_not_take_over(client, google) -> None:
    mine = ok(_google(client, _credential(), **NAMES))["user"]
    details = refused(_google(client, _credential(sub="200"), **NAMES), "GOOGLE_REFUSED")
    assert details == {"reason": "use_email", "email": "layla@gmail.com"}
    # Nor when it comes with a code for the address.
    again = ok(_by_code(client, "layla@gmail.com", credential=_credential(sub="200")))
    assert again["user"]["id"] == mine["id"]
    refused(_google(client, _credential(sub="200")), "GOOGLE_REFUSED")
    assert _rows("SELECT google_sub FROM users") == [("100",)]


def test_google_does_not_vouch_for_every_address(client, google) -> None:
    credential = _credential(LAYLA)
    details = refused(_google(client, credential, **NAMES), "GOOGLE_REFUSED")
    assert details == {"reason": "use_email", "email": LAYLA}
    assert _rows("SELECT id FROM users") == []
    mine = ok(_by_code(client, credential=credential, **NAMES))["user"]
    assert ok(_google(client, credential))["user"]["id"] == mine["id"], "one press from now on"
    ok(
        _google(
            client, _credential("samia@company.example", sub="300", hd="company.example"), **NAMES
        )
    )


@pytest.mark.parametrize("wrong", ["address", "signature", "taken", "nonsense"])
def test_a_credential_beside_a_code_that_does_not_fit_is_ignored(client, google, wrong) -> None:
    if wrong == "taken":
        ok(_google(client, _credential("samia@gmail.com"), **NAMES))
    credential = {
        "address": _credential("somebody@else.example"),
        "signature": jwt.encode(_said(LAYLA), KEYS["second"], "RS256", {"kid": "first"}),
        "taken": _credential(LAYLA),
        "nonsense": "not a token",
    }[wrong]
    mine = ok(_by_code(client, credential=credential, **NAMES))["user"]
    found = _rows("SELECT google_sub FROM users WHERE id = :id", id=mine["id"])
    assert found == [(None,)]


def test_an_address_somebody_only_typed_is_not_theirs(client, world: World) -> None:
    typed = world.person("محتال", proven="whatsapp")
    _rows("UPDATE users SET email = :e, email_key = :e WHERE id = :id", e=LAYLA, id=typed.id)
    mine = ok(_by_code(client, **NAMES))["user"]
    assert mine["id"] != str(typed.id)
    assert mine["email"] == LAYLA
    assert typed.get("/users/me")["email"] is None


def test_an_unfinished_sign_up_is_replaced_with_its_password(client) -> None:
    form = {
        "first_name": "محتال",
        "last_name": "كان",
        "phone": "0944123456",
        "email": LAYLA,
        "password": "not her password",
        "locale": "ar",
        "channel": "email",
    }
    ok(client.post("/api/v1/auth/signup", json=form), 201)
    mine = ok(_by_code(client, **NAMES))["user"]
    assert (mine["first_name"], mine["phone"]) == ("ليلى", None)
    login = {"identifier": LAYLA, "password": "not her password"}
    refused(client.post("/api/v1/auth/login", json=login), "INVALID_CREDENTIALS")
    assert len(_rows("SELECT id FROM users")) == 1


def test_all_at_the_same_moment_make_one_account(client, google) -> None:
    ok(_start(client, "layla@gmail.com"), 202)
    code, ready = _codes()[0], threading.Barrier(6)
    answers: list[Any] = []

    def ask(by_google: bool) -> None:
        own = TestClient(app)
        ready.wait()
        if by_google:
            answers.append(_google(own, _credential(), **NAMES))
        else:
            answers.append(_verify(own, code, "layla@gmail.com", **NAMES))

    threads = [threading.Thread(target=ask, args=(n % 2 == 0,)) for n in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    [user] = _rows("SELECT id FROM users")
    assert [ok(answer)["user"]["id"] for answer in answers] == [str(user.id)] * 6


def test_somebody_suspended_stays_outside(client, google) -> None:
    mine = ok(_google(client, _credential(), **NAMES))["user"]
    _rows("UPDATE users SET suspended_at = now() WHERE id = :id", id=mine["id"])
    refused(_google(client, _credential()), "ACCOUNT_SUSPENDED")
    refused(_by_code(client, "layla@gmail.com"), "ACCOUNT_SUSPENDED")


# --- What Google did not say (item 59) ----------------------------------------
def _signed_with_the_public_key(encoding: serialization.Encoding) -> str:
    """Forged by hand, because no library lets a public key be used as a password."""
    form = serialization.PublicFormat.SubjectPublicKeyInfo
    secret = KEYS["first"].public_key().public_bytes(encoding, form)

    def part(value: bytes) -> bytes:
        return base64.urlsafe_b64encode(value).rstrip(b"=")

    header = {"alg": "HS256", "typ": "JWT", "kid": "first"}
    head = b".".join(part(json.dumps(value).encode()) for value in (header, _said()))
    return (head + b"." + part(hmac.new(secret, head, hashlib.sha256).digest())).decode()


def _changed_afterwards() -> str:
    head, _, mark = _credential().split(".")
    _, body, _ = _credential("samia@gmail.com").split(".")
    return f"{head}.{body}.{mark}"


FORGED: dict[str, Callable[[], str]] = {
    "for another website": lambda: _credential(aud="somebody.else"),
    "for no website": lambda: _credential(aud=...),
    "from somebody else": lambda: _credential(iss="https://accounts.example.com"),
    "from nobody": lambda: _credential(iss=...),
    "too old": lambda: _credential(exp=int(clock.utcnow().timestamp()) - 120),
    "without an end": lambda: _credential(exp=...),
    "address not checked": lambda: _credential(email_verified=False),
    "address checked, in words": lambda: _credential(email_verified="true"),
    "address not mentioned": lambda: _credential(email_verified=...),
    "without an address": lambda: _credential(email=...),
    "without a sub": lambda: _credential(sub=...),
    "with another key": lambda: jwt.encode(_said(), KEYS["second"], "RS256", {"kid": "first"}),
    "with an unknown key": lambda: _credential(key="second"),
    "without a key id": lambda: jwt.encode(_said(), KEYS["first"], "RS256"),
    "with RS512": lambda: jwt.encode(_said(), KEYS["first"], "RS512", {"kid": "first"}),
    "unsigned": lambda: jwt.encode(_said(), "", "none", {"kid": "first"}),
    "HS256, key as PEM": lambda: _signed_with_the_public_key(serialization.Encoding.PEM),
    "HS256, key as DER": lambda: _signed_with_the_public_key(serialization.Encoding.DER),
    "changed afterwards": _changed_afterwards,
    "no token at all": lambda: "a.b.c",
}


@pytest.mark.parametrize("name", FORGED)
def test_only_what_google_signed_counts(client, google, name: str) -> None:
    answer = _google(client, FORGED[name](), **NAMES)
    assert answer.status_code == 401
    assert refused(answer, "GOOGLE_REFUSED") == {"reason": "invalid"}
    assert _rows("SELECT id FROM users") == []


@pytest.mark.parametrize(
    "changes", [{}, {"aud": "android.example"}, {"iss": "accounts.google.com"}]
)
def test_the_same_credential_untouched_is_good(client, google, changes) -> None:
    ok(_google(client, _credential(**changes), **NAMES))


def test_google_is_asked_as_rarely_as_it_wishes(client, google, monkeypatch) -> None:
    now = time.monotonic()
    monkeypatch.setattr("app.core.google_id.time.monotonic", lambda: now)
    ok(_google(client, _credential(), **NAMES))
    now += 19_000
    ok(_google(client, _credential()))
    assert google.asked == 1
    google.shown = ["second"]
    ok(_google(client, _credential(key="second")))
    assert google.asked == 2, "a new key id is worth a question"
    for _ in range(3):
        refused(_google(client, _credential(key="first")), "GOOGLE_REFUSED")
    assert google.asked == 2, "an invented one is not, more than once a minute"
    now += 20_001
    ok(_google(client, _credential(key="second")))
    assert google.asked == 3


def test_when_google_cannot_be_reached(client, google) -> None:
    google.status = 500
    answer = _google(client, _credential(), **NAMES)
    assert answer.status_code == 503
    refused(answer, "GOOGLE_UNREACHABLE")
    refused(_google(client, _credential(), **NAMES), "GOOGLE_UNREACHABLE")
    assert google.asked == 1, "not asked again at once"
    ok(_by_code(client, credential=_credential(LAYLA), **NAMES))


def test_google_switched_off(client, google, monkeypatch) -> None:
    monkeypatch.setattr(settings, "google_client_ids", [])
    assert refused(_google(client, _credential()), "FEATURE_OFF") == {"feature": "google"}
    assert ok(client.get("/api/v1/config"))["sign_in"]["google_client_id"] is None


# --- Codes (item 62) ----------------------------------------------------------
def test_a_code_is_used_up_by_success_and_not_by_a_question(client, travel) -> None:
    ok(_start(client), 202)
    code = _codes()[0]
    for more in ({}, {"first_name": "ليلى"}, {"last_name": "الحلبي"}):
        details = refused(_verify(client, code, **more), "NAME_NEEDED")
        assert details == {"first_name": None, "last_name": None, **more}
    mine = ok(_verify(client, code, **NAMES))["user"]
    # A phone that never saw the answer asks again within the minute.
    assert ok(_verify(client, code))["user"]["id"] == mine["id"]
    travel(seconds=61)
    refused(_verify(client, code), "CODE_EXPIRED")


def test_the_answer_says_nothing_about_the_address(client, travel) -> None:
    new = ok(_start(client), 202)
    assert new == {"expires_in": 600, "resend_after": 60, "dev_code": None, "button": False}
    assert 1 <= refused(_start(client), "RATE_LIMITED")["retry_after_s"] <= 61
    ok(_verify(client, _codes()[0], **NAMES))
    assert 1 <= refused(_start(client, LAYLA.upper()), "RATE_LIMITED")["retry_after_s"] <= 61
    travel(seconds=61)
    assert ok(_start(client), 202) == new


def test_codes_run_out(client, travel) -> None:
    ok(_start(client), 202)
    travel(minutes=10, seconds=1)
    refused(_verify(client, _codes()[0], **NAMES), "CODE_EXPIRED")
    refused(_verify(client, "123456", "nobody@example.com"), "CODE_EXPIRED")


def test_five_wrong_tries(client) -> None:
    ok(_start(client), 202)
    for left in (4, 3, 2, 1, 0):
        details = refused(_verify(client, _wrong()), "WRONG_CODE")
        assert details == {"method": "email", "attempts_left": left}
    refused(_verify(client, _codes()[0], **NAMES), "CODE_EXPIRED")


def test_five_codes_a_day(client, travel) -> None:
    for _ in range(5):
        ok(_start(client), 202)
        travel(minutes=2)
    wait = refused(_start(client), "RATE_LIMITED")["retry_after_s"]
    assert 23 * 3600 < wait < 24 * 3600
    ok(_start(client, "samia@example.com"), 202)
    travel(hours=24)
    ok(_start(client), 202)


def test_nobody_is_shut_out_from_another_network(client, networks, monkeypatch) -> None:
    # The general limits are on as well, for they must not shut anybody out either.
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    stranger, layla, phone = "203.0.113.7", "198.51.100.20", "192.0.2.99"
    ok(_start(client, at=layla), 202)
    mine = _codes()[0]
    ok(_start(client, at=stranger), 202)
    for _ in range(5):
        refused(_verify(client, _wrong(), at=stranger), "WRONG_CODE")
    refused(_verify(client, mine, at=stranger, **NAMES), "CODE_EXPIRED")
    for _ in range(20):
        assert _verify(client, _wrong(), at=stranger).status_code in (410, 429)
    # Her code still works, and from the network her phone moved to meanwhile.
    ok(_verify(client, mine, at=phone, **NAMES))


def test_all_networks_together_have_a_ceiling(client, networks, travel) -> None:
    for number in range(15):
        ok(_start(client, at=f"203.0.113.{number // 5}"), 202)
        travel(minutes=2)
    refused(_start(client, at="198.51.100.1"), "RATE_LIMITED")
    for number in range(15):
        refused(_verify(client, _wrong(), at=f"203.0.113.{number // 4}"), "WRONG_CODE")
    refused(_verify(client, _codes()[0], at="198.51.100.1", **NAMES), "CODE_EXPIRED")


def test_networks_are_not_stored_as_addresses(client, networks) -> None:
    ok(_start(client, at="203.0.113.7"), 202)
    refused(_verify(client, _wrong(), at="203.0.113.7"), "WRONG_CODE")
    [row] = _rows("SELECT network, tries::text AS tries FROM sign_in_codes")
    assert "203.0.113" not in row.network + row.tries
    assert json.loads(row.tries) == {row.network: 1}


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"email": "no address"}, "email"),
        ({"email": f"{'x' * 300}@example.com"}, "email"),
        ({}, "email"),
        ({"email": LAYLA, "locale": "de"}, "locale"),
    ],
)
def test_addresses_that_make_no_sense(client, body, field) -> None:
    answer = client.post("/api/v1/auth/email/start", json=body)
    assert refused(answer, "VALIDATION_ERROR")["field"] == field


# --- Development and production -----------------------------------------------
def test_the_code_is_shown_in_development_but_never_an_administrators(
    client, world: World, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "app_env", "development")
    assert ok(_start(client), 202)["dev_code"] == _codes()[0]
    admin = world.admin().get("/users/me")["email"]
    assert ok(_start(client, admin), 202)["dev_code"] is None
    monkeypatch.setattr(settings, "email_provider", "smtp")
    assert ok(_start(client, "samia@example.com"), 202)["dev_code"] is None


def test_without_a_sender_codes_are_off_on_a_server(client, monkeypatch) -> None:
    assert ok(client.get("/api/v1/config"))["sign_in"] == {
        "google_client_id": "website.example",
        "email": True,
        "password": True,
    }
    monkeypatch.setattr(settings, "app_env", "production")
    assert refused(_start(client), "FEATURE_OFF") == {"feature": "email"}
    assert ok(client.get("/api/v1/config"))["sign_in"]["email"] is False


def test_the_code_is_mailed(client, monkeypatch) -> None:
    from app.db.session import SessionLocal
    from app.services import jobs

    sent: list[tuple[str, str, str]] = []

    class Post:
        def send(self, to: str, subject: str, body: str, html: str | None = None) -> None:
            assert html is None, "without an address of the website there is no button"
            sent.append((to, subject, body))

    monkeypatch.setattr(settings, "email_provider", "smtp")
    monkeypatch.setattr(jobs, "email", Post)
    body = {"email": "La.Yla+food@gmail.com", "locale": "en"}
    ok(client.post("/api/v1/auth/email/start", json=body), 202)
    with SessionLocal() as db:
        [job_id] = jobs.lease(db, 5)
    assert jobs.run(job_id)
    [(to, subject, message)] = sent
    assert to == "La.Yla+food@gmail.com"
    assert _codes()[0] in message and "sign in" in subject + message


# --- Passwords ----------------------------------------------------------------
def test_passwords_for_administrators_only(client, world: World, monkeypatch) -> None:
    samia, admin = world.person(), world.admin()
    monkeypatch.setattr(settings, "password_sign_in", "admins")
    new = {"phone": "0944123456", "email": LAYLA, "password": "long enough"}
    nobody = str(uuid.uuid4())
    reset = {"identifier": samia.phone, "code": "123456", "new_password": "long enough"}
    closed = {
        "signup": {**NAMES, **new, "locale": "ar", "channel": "email"},
        "resend": {"user_id": nobody},
        "verify": {"user_id": nobody, "code": "123456"},
        "password/forgot": {"identifier": samia.phone},
        "password/reset": reset,
    }
    for path, body in closed.items():
        answer = client.post(f"/api/v1/auth/{path}", json=body)
        assert answer.status_code == 501, path
        assert refused(answer, "FEATURE_OFF") == {"feature": "password"}

    def login(phone: str, password: str = "demo12345") -> Any:
        body = {"identifier": phone, "password": password}
        return client.post("/api/v1/auth/login", json=body)

    assert ok(login(admin.phone))["user"]["role"] == "admin"
    right, wrong = login(samia.phone), login(samia.phone, "wrong password")
    assert refused(right, "INVALID_CREDENTIALS") == refused(wrong, "INVALID_CREDENTIALS")
    assert ok(client.get("/api/v1/config"))["sign_in"]["password"] is False


# --- Phone and leaving --------------------------------------------------------
def test_a_phone_number_can_be_added_later(client, world: World) -> None:
    mine = ok(_by_code(client, **NAMES))
    headers = {"Authorization": f"Bearer {mine['access_token']}"}

    def patch(phone: str | None) -> Any:
        return client.patch("/api/v1/users/me", json={"phone": phone}, headers=headers)

    me = ok(patch("0944 123 456"))
    assert (me["phone"], me["phone_verified"]) == ("+963944123456", False)
    refused(patch(world.person(proven="whatsapp").phone), "PHONE_TAKEN")
    typed = world.person(proven="email").phone
    assert ok(patch(typed))["phone"] == typed, "nobody proved it"
    assert refused(patch("12"), "VALIDATION_ERROR")["field"] == "phone"
    assert ok(patch(None))["phone"] is None


def test_a_proven_number_stays_proven_when_nothing_changes(world: World) -> None:
    samia = world.person(proven="whatsapp")
    same = ok(samia.request("PATCH", "/users/me", json={"phone": samia.phone}))
    assert same["phone_verified"] is True
    other = ok(samia.request("PATCH", "/users/me", json={"phone": "0944123456"}))
    assert other["phone_verified"] is False


def test_leaving_without_a_password(client, google) -> None:
    mine = ok(_google(client, _credential(), **NAMES))
    headers = {"Authorization": f"Bearer {mine['access_token']}"}

    def leave(**body: Any) -> Any:
        return client.request("DELETE", "/api/v1/users/me", json=body, headers=headers)

    refused(leave(), "INVALID_CREDENTIALS")
    refused(leave(password="!"), "INVALID_CREDENTIALS")
    ok(_start(client, "samia@example.com"), 202)
    refused(leave(code=_codes()[0]), "CODE_EXPIRED")
    ok(_start(client, "layla@gmail.com"), 202)
    refused(leave(code=_wrong()), "WRONG_CODE")
    ok(leave(code=_codes()[0]), 204)
    # The address and the Google account are free again, for a new person.
    assert refused(_google(client, _credential()), "NAME_NEEDED")["first_name"] == "Layla"


def test_the_code_that_opened_does_not_delete(client) -> None:
    mine = ok(_by_code(client, **NAMES))
    headers = {"Authorization": f"Bearer {mine['access_token']}"}
    body = {"code": _codes()[0]}
    answer = client.request("DELETE", "/api/v1/users/me", json=body, headers=headers)
    refused(answer, "CODE_EXPIRED")


def test_staff_by_address(client, world: World) -> None:
    owner = world.person("عبد الرحمن")
    members = f"/providers/{owner.open_shop()['id']}/members"
    helper = ok(_by_code(client, **NAMES))["user"]
    added = ok(owner.post(members, {"email": LAYLA.upper()}), 201)
    assert added["user_id"] == helper["id"]
    by_phone = world.person("ريم", proven="whatsapp")
    ok(owner.post(members, {"phone": by_phone.phone}), 201)
    # What somebody only typed is not theirs, and may be somebody else's.
    refused(owner.post(members, {"email": world.person(proven="whatsapp").email}), "NOT_FOUND")
    refused(owner.post(members, {"phone": world.person(proven="email").phone}), "NOT_FOUND")
    refused(owner.post(members, {}), "VALIDATION_ERROR")
    refused(owner.post(members, {"email": LAYLA, "phone": "0944123456"}), "VALIDATION_ERROR")


# --- The first administrator --------------------------------------------------
def test_the_command_for_the_first_administrator(client, monkeypatch) -> None:
    from app.db.session import SessionLocal
    from app.make_admin import make

    monkeypatch.setattr(settings, "password_sign_in", "admins")

    def appoint(address: str) -> str:
        with SessionLocal() as db:
            return make(db, address)

    def login(password: str) -> Any:
        body = {"identifier": LAYLA, "password": password}
        return client.post("/api/v1/auth/login", json=body)

    mine = ok(_by_code(client, **NAMES))["user"]
    first = appoint(LAYLA.upper())
    user = ok(login(first))["user"]
    assert (user["id"], user["role"]) == (mine["id"], "admin")
    second = appoint(LAYLA)
    refused(login(first), "INVALID_CREDENTIALS")
    ok(login(second))
    appoint("new@example.com")
    assert len(_rows("SELECT id FROM users WHERE role = 'admin'")) == 2
