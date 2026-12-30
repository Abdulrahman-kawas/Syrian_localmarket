"""Signing up, getting in, staying in, leaving."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import text

from app.core import proof
from app.db.session import SessionLocal, engine
from tests.conftest import requires_db
from tests.world import World, number_now, ok, refused

pytestmark = requires_db

PASSWORD = "كلمة سر طويلة"


def _scalar(sql: str, **params: Any) -> Any:
    with engine.connect() as connection:
        return connection.scalar(text(sql), params)


def _form(**changes: Any) -> dict[str, Any]:
    tail = uuid.uuid4().int % 10**7
    base = {
        "first_name": "عبد الرحمن",
        "last_name": "الحلبي",
        "phone": f"094{tail:07d}",
        "email": f"u{tail}@Example.com",
        "password": PASSWORD,
        "locale": "ar",
        "channel": "email",
    }
    return {**base, **changes}


def _signup(client, **changes: Any) -> Any:
    return client.post("/api/v1/auth/signup", json=_form(**changes))


def _code(user_id: str, purpose: str = "verify") -> str:
    code_id = _scalar(
        "SELECT id FROM account_codes WHERE user_id = :u AND purpose = :p"
        " ORDER BY created_at DESC, id DESC LIMIT 1",
        u=user_id,
        p=purpose,
    )
    return proof.account_code(code_id)


def _verify(client, user_id: str, code: str | None = None) -> Any:
    body = {"user_id": user_id, "code": code or _code(user_id)}
    return client.post("/api/v1/auth/verify", json=body)


def _join(client, **changes: Any) -> Any:
    user_id = ok(_signup(client, **changes), 201)["user_id"]
    return ok(_verify(client, user_id))


def _login(client, identifier: str, password: str = PASSWORD) -> Any:
    body = {"identifier": identifier, "password": password}
    return client.post("/api/v1/auth/login", json=body)


def _get(client, tokens, path: str = "/users/me") -> Any:
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    return client.get(f"/api/v1{path}", headers=headers)


# --- Signing up ---------------------------------------------------------------
def test_sign_up_verify_and_be_somebody(client) -> None:
    sent = ok(_signup(client, phone="0944 123 456", email="Layla@Example.com"), 201)
    assert sent["dev_code"] is None, "only ever shown in development"
    assert (sent["channel"], sent["expires_in"], sent["resend_after"]) == ("email", 600, 60)
    tokens = ok(_verify(client, sent["user_id"]))
    me = tokens["user"]
    assert (me["phone"], me["email"]) == ("+963944123456", "layla@example.com")
    assert (me["phone_verified"], me["email_verified"]) == (False, True)
    assert me["first_name"] == "عبد الرحمن" and me["role"] == "user"
    assert tokens["expires_in"] == 1800
    assert ok(_get(client, tokens)) == me


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"phone": "12"}, "phone"),
        ({"phone": "hello"}, "phone"),
        ({"email": None}, "email"),
        ({"email": "not-an-address"}, "email"),
        ({"password": "short"}, "password"),
        ({"password": "x" * 129}, "password"),
        ({"first_name": "  "}, "first_name"),
        ({"channel": "sms"}, "channel"),
    ],
)
def test_forms_that_make_no_sense(client, changes, field) -> None:
    assert refused(_signup(client, **changes), "VALIDATION_ERROR")["field"] == field


def test_nobody_signs_up_as_an_administrator(client) -> None:
    assert _join(client, role="admin")["user"]["role"] == "user"


@pytest.mark.parametrize(
    "written", ["0944000111", "963944000111", "00963944000111", "+963 944 000 111", "٠٩٤٤٠٠٠١١١"]
)
def test_one_number_however_it_is_written(client, written: str) -> None:
    _join(client, phone=written)
    refused(_signup(client, phone="+963944000111"), "PHONE_TAKEN")
    assert ok(_login(client, "٠٩٤٤ ٠٠٠ ١١١"))["user"]["phone"] == "+963944000111"


def test_one_account_per_address(client) -> None:
    _join(client, email="one@example.com")
    refused(_signup(client, email="ONE@example.com"), "EMAIL_TAKEN")


def test_an_unfinished_sign_up_blocks_nobody_and_is_not_revealed(client) -> None:
    first = _signup(client, phone="0944000222", email="same@example.com")
    second = _signup(client, phone="0944000222", email="same@example.com")
    assert first.status_code == second.status_code == 201
    hide = {"user_id"}
    a, b = ({k: v for k, v in r.json().items() if k not in hide} for r in (first, second))
    assert a == b


# --- Codes --------------------------------------------------------------------
def test_five_wrong_codes_and_it_is_over(client) -> None:
    user_id = ok(_signup(client), 201)["user_id"]
    right = _code(user_id)
    wrong = f"{(int(right) + 1) % 10**6:06d}"
    for left in (4, 3, 2, 1, 0):
        details = refused(_verify(client, user_id, wrong), "WRONG_CODE")
        assert details == {"method": "email", "attempts_left": left}
    refused(_verify(client, user_id, right), "CODE_EXPIRED")
    refused(_verify(client, str(uuid.uuid4()), "123456"), "CODE_EXPIRED")


def test_codes_last_ten_minutes(client, travel) -> None:
    user_id = ok(_signup(client), 201)["user_id"]
    travel(minutes=10, seconds=1)
    refused(_verify(client, user_id), "CODE_EXPIRED")


def test_verifying_twice_is_forgiven_for_a_minute(client, travel) -> None:
    user_id = ok(_signup(client), 201)["user_id"]
    ok(_verify(client, user_id))
    ok(_verify(client, user_id))
    travel(seconds=61)
    refused(_verify(client, user_id), "CODE_EXPIRED")


def test_resend_after_a_minute_and_five_a_day(client, travel) -> None:
    user_id = ok(_signup(client), 201)["user_id"]
    old = _code(user_id)

    def resend() -> Any:
        return client.post("/api/v1/auth/resend", json={"user_id": user_id})

    answer = resend()
    assert 0 < refused(answer, "RATE_LIMITED")["retry_after_s"] <= 60
    assert answer.headers["retry-after"]
    for _ in range(4):
        travel(seconds=61)
        ok(resend())
    travel(seconds=61)
    assert refused(resend(), "RATE_LIMITED")["retry_after_s"] > 3600
    assert _code(user_id) != old
    refused(_verify(client, user_id, old), "WRONG_CODE")
    ok(_verify(client, user_id))


def test_codes_are_not_stored(client) -> None:
    user_id = ok(_signup(client), 201)["user_id"]
    with engine.connect() as connection:
        row = connection.execute(text("SELECT * FROM account_codes")).one()
    assert _code(user_id) not in str(tuple(row))


# --- A number changes hands ---------------------------------------------------
def test_whoever_proves_a_number_by_whatsapp_gets_it(client) -> None:
    first = _join(client, phone="0944000333")
    second = _join(client, phone="0944000333", channel="whatsapp", email=None)
    assert second["user"]["phone_verified"] is True
    before = ok(_get(client, first))
    assert before["phone"] is None and before["unread_notices"] == 1
    assert _scalar("SELECT type FROM notices") == "phone_moved"
    refused(_signup(client, phone="0944000333", channel="whatsapp"), "PHONE_TAKEN")


# --- Getting in ---------------------------------------------------------------
def test_login_never_says_whether_an_account_exists(client) -> None:
    tokens = _join(client, phone="0944000444", email="real@example.com")
    answers = [
        _login(client, "0944000444", "wrong password"),
        _login(client, "real@example.com", "wrong password"),
        _login(client, "0944999999", "wrong password"),
        _login(client, "nobody@example.com", PASSWORD),
        _login(client, "???", PASSWORD),
    ]
    assert {a.status_code for a in answers} == {401}
    assert len({a.text for a in answers}) == 1
    assert ok(_login(client, "REAL@example.com"))["user"]["id"] == tokens["user"]["id"]


def test_login_before_verifying_sends_a_new_code(client, travel) -> None:
    user_id = ok(_signup(client, phone="0944000555"), 201)["user_id"]
    old = _code(user_id)
    refused(_login(client, "0944000555", "wrong password"), "INVALID_CREDENTIALS")
    travel(seconds=61)
    details = refused(_login(client, "0944000555"), "NOT_VERIFIED")
    assert details == {"user_id": user_id, "channel": "email"}
    assert _code(user_id) != old
    ok(_verify(client, user_id))
    ok(_login(client, "0944000555"))


def test_visitors_and_nonsense_tokens(client) -> None:
    refused(client.get("/api/v1/users/me"), "UNAUTHORIZED")
    for header in ("Bearer x.y.z", "Bearer ", "Basic abc", "nonsense"):
        # Even where signing in is optional, a bad token is an error, not a visitor.
        for path in ("/users/me", "/listings"):
            answer = client.get(f"/api/v1{path}", headers={"Authorization": header})
            refused(answer, "UNAUTHORIZED")


# --- Staying in ---------------------------------------------------------------
def _refresh(client, token: str) -> Any:
    return client.post("/api/v1/auth/refresh", json={"refresh_token": token})


def test_refresh_rotates_and_forgives_a_lost_answer(client, travel) -> None:
    tokens = _join(client)
    second = ok(_refresh(client, tokens["refresh_token"]))
    assert second["refresh_token"] != tokens["refresh_token"]
    # The phone never saw that answer and asks again: it gets the very same token.
    travel(seconds=50)
    assert ok(_refresh(client, tokens["refresh_token"]))["refresh_token"] == second["refresh_token"]
    third = ok(_refresh(client, second["refresh_token"]))
    ok(_get(client, third))


def test_a_stolen_refresh_token_ends_the_session(client, travel) -> None:
    tokens = _join(client)
    newer = ok(_refresh(client, tokens["refresh_token"]))
    travel(seconds=61)
    refused(_refresh(client, tokens["refresh_token"]), "REFRESH_INVALID")
    refused(_refresh(client, newer["refresh_token"]), "REFRESH_INVALID")
    refused(_get(client, newer), "UNAUTHORIZED")


def test_sessions_last_90_days_from_the_last_use(client, travel) -> None:
    token = _join(client)["refresh_token"]
    travel(days=89)
    token = ok(_refresh(client, token))["refresh_token"]
    travel(days=89)
    token = ok(_refresh(client, token))["refresh_token"]
    travel(days=91)
    refused(_refresh(client, token), "REFRESH_INVALID")
    refused(_refresh(client, "abc"), "REFRESH_INVALID")
    refused(_refresh(client, token[:-2] + "AA"), "REFRESH_INVALID")


def test_logout_ends_this_session_only(client) -> None:
    tokens = _join(client, phone="0944000666")
    other = ok(_login(client, "0944000666"))
    body = {"refresh_token": tokens["refresh_token"]}
    ok(client.post("/api/v1/auth/logout", json=body), 204)
    refused(_get(client, tokens), "UNAUTHORIZED")
    refused(_refresh(client, tokens["refresh_token"]), "REFRESH_INVALID")
    ok(_get(client, other))


# --- Forgetting ---------------------------------------------------------------
def test_forgotten_password(client) -> None:
    tokens = _join(client, phone="0944000777", email="f@example.com")
    ask = [
        client.post("/api/v1/auth/password/forgot", json={"identifier": who})
        for who in ("f@example.com", "nobody@example.com", "0999999999", "x@y")
    ]
    assert {a.status_code for a in ask} == {202} and len({a.text for a in ask}) == 1

    def reset(code: str, password: str = "another password") -> Any:
        body = {"identifier": "0944000777", "code": code, "new_password": password}
        return client.post("/api/v1/auth/password/reset", json=body)

    right = _code(tokens["user"]["id"], "reset")
    refused(reset(f"{(int(right) + 1) % 10**6:06d}"), "WRONG_CODE")
    refused(reset(right, "short"), "VALIDATION_ERROR")
    ok(reset(right), 204)
    refused(reset(right), "CODE_EXPIRED")
    refused(_get(client, tokens), "UNAUTHORIZED")
    refused(_login(client, "0944000777"), "INVALID_CREDENTIALS")
    ok(_login(client, "0944000777", "another password"))


def test_a_sign_up_code_does_not_reset_a_password(client) -> None:
    tokens = _join(client, phone="0944000888")
    body = {
        "identifier": "0944000888",
        "code": _code(tokens["user"]["id"]),
        "new_password": "another password",
    }
    refused(client.post("/api/v1/auth/password/reset", json=body), "CODE_EXPIRED")


# --- The account --------------------------------------------------------------
def test_change_my_name_language_and_governorate(world: World) -> None:
    person = world.person()
    changed = ok(
        person.request(
            "PATCH",
            "/users/me",
            json={"first_name": "سمر", "locale": "en", "governorate": "SY-LA", "role": "admin"},
        )
    )
    assert (changed["first_name"], changed["locale"], changed["governorate"], changed["role"]) == (
        "سمر",
        "en",
        "SY-LA",
        "user",
    )
    for bad in ({"first_name": None}, {"governorate": "LB"}, {"locale": "fr"}):
        refused(person.request("PATCH", "/users/me", json=bad), "VALIDATION_ERROR")


def test_push_is_off_until_it_is_configured(world: World) -> None:
    body = {"platform": "android", "token": "ExponentPushToken[x]"}
    answer = world.person().request("PUT", "/users/me/device", json=body)
    assert refused(answer, "FEATURE_OFF") == {"feature": "push"}


def test_a_suspended_person_is_out_at_once(world: World) -> None:
    person = world.person()
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE users SET suspended_at = now() WHERE id = :u"), {"u": person.id}
        )
    refused(person.request("GET", "/users/me"), "ACCOUNT_SUSPENDED")
    refused(person.request("GET", "/listings"), "ACCOUNT_SUSPENDED")
    refused(_login(world.client, person.phone, "demo12345"), "ACCOUNT_SUSPENDED")


# --- Leaving ------------------------------------------------------------------
def test_leaving_erases_the_person_but_not_what_was_handed_over(world: World) -> None:
    giver, receiver, listing, claim = world.agreed()

    def leave(person, password: str = "demo12345") -> Any:
        return person.request("DELETE", "/users/me", json={"password": password})

    refused(leave(receiver, "wrong"), "INVALID_CREDENTIALS")
    assert refused(leave(receiver), "HAS_LIVE_CLAIMS") == {"count": 1}
    refused(leave(giver), "HAS_LIVE_CLAIMS")
    ok(giver.finish(claim, "live_type", number=number_now(claim)))
    extra = giver.share()
    ok(leave(giver), 204)
    ok(leave(receiver), 204)
    refused(giver.request("GET", "/users/me"), "UNAUTHORIZED")
    refused(_login(world.client, giver.phone, "demo12345"), "INVALID_CREDENTIALS")
    refused(world.client.get(f"/api/v1/listings/{extra['id']}"), "NOT_FOUND")
    left = _scalar(
        "SELECT count(*) FROM users WHERE id IN (:a, :b)"
        " AND phone IS NULL AND email IS NULL AND deleted_at IS NOT NULL",
        a=giver.id,
        b=receiver.id,
    )
    assert left == 2

    trace = world.admin().get("/admin/trace", listing_id=listing["id"])
    assert trace["chain_valid"] is True
    handed = next(e for e in trace["events"] if e["event"] == "handed_over")
    assert (handed["giver"]["name"], handed["giver"]["phone"]) == ("ليلى تجربة", giver.phone)
    assert handed["receiver"]["name"] == "سامية تجربة"
    assert trace["takers"][0]["person"]["phone"] == receiver.phone
    # The number is free for a new account.
    with SessionLocal() as db:
        assert (
            db.scalar(text("SELECT count(*) FROM users WHERE phone = :p"), {"p": giver.phone}) == 0
        )
    _join(world.client, phone=giver.phone)


def test_a_withdrawn_offer_keeps_its_trace(world: World) -> None:
    giver, _, listing, claim = world.agreed()
    path = f"/listings/{listing['id']}"
    assert refused(giver.request("DELETE", path), "HAS_LIVE_CLAIMS") == {"count": 1}
    ok(giver.request("DELETE", path + "?cancel_claims=true"), 204)
    trace = world.admin().get("/admin/trace", claim_id=claim["id"])
    assert trace["status"] == "withdrawn" and trace["chain_valid"]
    assert [e["event"] for e in trace["events"]][-2:] == ["cancelled", "withdrawn"]
    assert trace["takers"][0]["state"] == "cancelled"
