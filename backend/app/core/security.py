"""Passwords, access tokens and rotating refresh tokens."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core import clock
from app.core.config import settings

ACCESS_TOKEN_SECONDS = 30 * 60
_ALGORITHM = "HS256"


def _prepare(password: str) -> bytes:
    """bcrypt reads 72 bytes, which is only 36 Arabic letters, so hash first."""
    return base64.b64encode(hashlib.sha256(password.encode()).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prepare(password), bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    """Accepts hashes made here and the ones the first version of the app stored."""
    stored = hashed.encode("ascii", "replace")
    try:
        if bcrypt.checkpw(_prepare(plain), stored):
            return True
        return bcrypt.checkpw(plain.encode()[:72], stored)
    except ValueError:
        return False


# Compared against when the account does not exist, so both answers take equally long.
DUMMY_HASH = hash_password("no such account")


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    now = clock.utcnow()
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iat": now,
        "exp": now + timedelta(seconds=ACCESS_TOKEN_SECONDS),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=_ALGORITHM)


def read_access_token(token: str) -> AccessClaims | None:
    """The claims of a genuine, unexpired token, else None."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[_ALGORITHM],
            options={"require": ["sub", "sid", "exp"], "verify_exp": False, "verify_iat": False},
        )
        if datetime.fromtimestamp(int(payload["exp"]), UTC) <= clock.utcnow():
            return None
        return AccessClaims(uuid.UUID(payload["sub"]), uuid.UUID(payload["sid"]))
    except (jwt.PyJWTError, ValueError):
        return None


# --- Refresh tokens ----------------------------------------------------------
# A token is "session, number, signature". The database keeps only the current number, so
# it holds nothing a thief could use, and answering a repeated request (its first answer
# was lost on a weak network) can hand out the very same token again.
def _refresh_mac(session_id: uuid.UUID, number: int) -> bytes:
    message = f"refresh|{session_id}|{number}".encode()
    return hmac.new(settings.jwt_secret_key.encode(), message, hashlib.sha256).digest()


def create_refresh_token(session_id: uuid.UUID, number: int) -> str:
    raw = session_id.bytes + number.to_bytes(4, "big") + _refresh_mac(session_id, number)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def read_refresh_token(token: str) -> tuple[uuid.UUID, int] | None:
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
    except (binascii.Error, ValueError):
        return None
    if len(raw) != 52:
        return None
    session_id, number = uuid.UUID(bytes=raw[:16]), int.from_bytes(raw[16:20], "big")
    if not hmac.compare_digest(raw[20:], _refresh_mac(session_id, number)):
        return None
    return session_id, number
