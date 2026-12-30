"""Passwords and access tokens."""

from __future__ import annotations

import base64
import json
import uuid
from datetime import timedelta

import bcrypt
import jwt
import pytest

from app.core import clock, security
from app.core.config import settings

ARABIC = "كلمة سر طويلة بالعربي فيها أكتر من ستة وتلاتين حرف"


def test_password_round_trip() -> None:
    stored = security.hash_password("s3cret-pass")
    assert "s3cret" not in stored
    assert security.verify_password("s3cret-pass", stored)
    assert not security.verify_password("S3cret-pass", stored)
    assert security.hash_password("s3cret-pass") != stored


@pytest.mark.parametrize("password", ["x" * 72, ARABIC])
def test_every_letter_counts_even_after_72_bytes(password: str) -> None:
    stored = security.hash_password(password + "a")
    assert len((password + "a").encode()) > 72
    assert security.verify_password(password + "a", stored)
    assert not security.verify_password(password + "b", stored)


def test_passwords_of_the_first_version_still_work() -> None:
    old = bcrypt.hashpw(b"old-password", bcrypt.gensalt(4)).decode()
    assert security.verify_password("old-password", old)
    assert not security.verify_password("new-password", old)


@pytest.mark.parametrize("stored", ["", "not-a-hash", "$2b$12$short", "كلام"])
def test_a_broken_hash_opens_nothing(stored: str) -> None:
    assert security.verify_password("anything", stored) is False


def _token() -> tuple[uuid.UUID, uuid.UUID, str]:
    user, session = uuid.uuid4(), uuid.uuid4()
    return user, session, security.create_access_token(user, session)


def _forged(payload: dict[str, object], header: dict[str, str], signature: str = "") -> str:
    parts = [
        base64.urlsafe_b64encode(json.dumps(part).encode()).rstrip(b"=").decode()
        for part in (header, payload)
    ]
    return ".".join([*parts, signature])


def test_access_token_round_trip() -> None:
    user, session, token = _token()
    assert security.read_access_token(token) == security.AccessClaims(user, session)


def test_access_token_ends_after_half_an_hour(travel) -> None:
    _, _, token = _token()
    travel(minutes=29, seconds=55)
    assert security.read_access_token(token)
    travel(seconds=10)
    assert security.read_access_token(token) is None


def test_a_changed_token_is_refused() -> None:
    _, _, token = _token()
    head, body, signature = token.split(".")
    somebody_else = {"sub": str(uuid.uuid4()), "sid": str(uuid.uuid4()), "exp": 4_000_000_000}
    other_body = _forged(somebody_else, {"alg": "HS256", "typ": "JWT"}).split(".")[1]
    assert security.read_access_token(f"{head}.{other_body}.{signature}") is None
    assert security.read_access_token(f"{head}.{body}.{signature[::-1]}") is None
    assert security.read_access_token(token + "x") is None


def test_a_token_signed_by_nobody_or_somebody_else_is_refused() -> None:
    claims: dict[str, object] = {
        "sub": str(uuid.uuid4()),
        "sid": str(uuid.uuid4()),
        "exp": int((clock.utcnow() + timedelta(hours=1)).timestamp()),
    }
    assert security.read_access_token(_forged(claims, {"alg": "none", "typ": "JWT"})) is None
    assert security.read_access_token(jwt.encode(claims, "k" * 40, algorithm="HS256")) is None
    # The right key, but another algorithm than the one we use.
    other = jwt.encode(claims, settings.jwt_secret_key, algorithm="HS384")
    assert security.read_access_token(other) is None


@pytest.mark.parametrize("missing", ["sub", "sid", "exp"])
def test_a_token_must_say_who_and_until_when(missing: str) -> None:
    claims: dict[str, object] = {
        "sub": str(uuid.uuid4()),
        "sid": str(uuid.uuid4()),
        "exp": 4_000_000_000,
    }
    del claims[missing]
    token = jwt.encode(claims, settings.jwt_secret_key, algorithm="HS256")
    assert security.read_access_token(token) is None


def test_refresh_tokens_cannot_be_made_up() -> None:
    session = uuid.uuid4()
    token = security.create_refresh_token(session, 7)
    assert security.read_refresh_token(token) == (session, 7)
    raw = bytearray(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    raw[19] += 1  # the next number, with the signature of this one
    assert security.read_refresh_token(base64.urlsafe_b64encode(raw).decode()) is None
    for nonsense in ("", "abc", "كلام", "a" * 70):
        assert security.read_refresh_token(nonsense) is None
