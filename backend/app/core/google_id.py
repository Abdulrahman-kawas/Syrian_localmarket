"""Checks what "Sign in with Google" hands to a client: an ID token (contract 18.1).

It is a JWT signed by Google. Nothing in it is believed before the signature, the
audience, the issuer and the time are right.
"""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt

from app.core import clock
from app.core.config import settings
from app.core.email import is_google_mail
from app.core.errors import AppError
from app.core.logging import get_logger

logger = get_logger("app.google")

KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
_TIMEOUT_SECONDS = 4
_CLOCK_SKEW_SECONDS = 60
# An unknown key id means that Google has new keys, or that somebody invented it.
_ASK_AGAIN_SECONDS = 60
_AFTER_FAILURE_SECONDS = 10
_MAX_AGE = re.compile(r"max-age=(\d+)")


@dataclass(frozen=True)
class Identity:
    sub: str
    email: str
    first_name: str | None
    last_name: str | None
    # Whether Google itself runs the mailbox, so that nobody else can have it by now.
    vouched: bool


class _Keys:
    """Google's public keys, for as long as Google says they may be kept."""

    def __init__(self) -> None:
        self._keys: dict[str, Any] = {}
        self._loaded_at = self._until = self._not_before = float("-inf")
        self._lock = threading.Lock()

    def get(self, kid: str) -> Any | None:
        with self._lock:
            now = time.monotonic()
            if now >= self._until:
                if now < self._not_before or not self._load(now):
                    raise AppError("GOOGLE_UNREACHABLE")
            elif kid not in self._keys and now >= self._loaded_at + _ASK_AGAIN_SECONDS:
                self._load(now)
            return self._keys.get(kid)

    def clear(self) -> None:
        with self._lock:
            self._loaded_at = self._until = self._not_before = float("-inf")
            self._keys = {}

    def _load(self, now: float) -> bool:
        try:
            answer = httpx.get(KEYS_URL, timeout=_TIMEOUT_SECONDS).raise_for_status()
            found = {
                key["kid"]: jwt.PyJWK(key, algorithm="RS256").key
                for key in answer.json()["keys"]
                if key.get("kty") == "RSA"
            }
        except (httpx.HTTPError, ValueError, KeyError, TypeError, jwt.PyJWTError) as exc:
            logger.error("google_keys_unavailable", exc_info=exc)
            self._not_before = now + _AFTER_FAILURE_SECONDS
            self._loaded_at = now
            return False
        age = _MAX_AGE.search(answer.headers.get("cache-control", ""))
        self._keys, self._loaded_at = found, now
        self._until = now + (int(age[1]) if age else 0)
        return True


keys = _Keys()


def _refused() -> AppError:
    return AppError("GOOGLE_REFUSED", reason="invalid")


def check(credential: str) -> Identity:
    """Who Google says this is, or GOOGLE_REFUSED."""
    if not settings.google_client_ids:
        raise AppError("FEATURE_OFF", feature="google")
    try:
        header = jwt.get_unverified_header(credential)
        if header.get("alg") != "RS256":
            raise _refused()
        key = keys.get(str(header.get("kid")))
        if key is None:
            raise _refused()
        said = jwt.decode(
            credential,
            key,
            algorithms=["RS256"],
            audience=settings.google_client_ids,
            # The time is compared below, with the one clock of this app.
            options={
                "require": ["exp", "aud", "iss", "sub"],
                "verify_exp": False,
                "verify_iat": False,
                "verify_nbf": False,
            },
        )
    except jwt.PyJWTError:
        raise _refused() from None
    return _identity(said)


def _identity(said: dict[str, Any]) -> Identity:
    exp, sub, email = said["exp"], said["sub"], said.get("email")
    now = clock.utcnow().timestamp()
    good = (
        said["iss"] in _ISSUERS
        and isinstance(exp, int | float)
        and exp > now - _CLOCK_SKEW_SECONDS
        and isinstance(sub, str)
        and 0 < len(sub) <= 255
        and said.get("email_verified") is True
        and isinstance(email, str)
        and 3 <= len(email) <= 254
        and "@" in email[1:-1]
    )
    if not good:
        raise _refused()
    assert isinstance(email, str)
    return Identity(
        sub=sub,
        email=email,
        first_name=_name(said.get("given_name")),
        last_name=_name(said.get("family_name")),
        vouched=is_google_mail(email) or bool(said.get("hd")),
    )


def _name(value: object) -> str | None:
    text = value.replace("\x00", "").strip()[:50] if isinstance(value, str) else ""
    return text or None
