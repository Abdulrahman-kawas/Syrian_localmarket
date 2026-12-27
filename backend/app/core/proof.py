"""Numbers and signatures of a handover: docs/CONTRACT.md section 8.1, byte for byte.

Nothing here is ever stored. Everything is recomputed from two secrets and the claim, so
a stolen database contains no code that opens anything. ``docs/contract/vectors.json``
pins every value; the mobile app is tested against the same file.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import re
import struct
import uuid
from dataclasses import dataclass
from functools import lru_cache

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.core.config import settings

STEP_SECONDS = 60
# Accept two steps either way: slow typing, slow networks, slightly wrong clocks.
STEP_TOLERANCE = 2

_QR_TEXT = re.compile(r"^LM1:[A-Z2-7]{189}$")
_BODY_BYTES = 40
_TOKEN_BYTES = 104


def _h(key: bytes, text: str) -> bytes:
    return hmac.new(key, text.encode("ascii"), hashlib.sha256).digest()


def _u32(data: bytes) -> int:
    return int.from_bytes(data[:4], "big")


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def step_of(unix_seconds: float) -> int:
    return int(unix_seconds // STEP_SECONDS)


def live_key(claim_id: uuid.UUID, pepper: bytes | None = None) -> bytes:
    return _h(pepper or settings.proof_pepper_bytes, f"lm1|live|{claim_id}")


def pickup_code(claim_id: uuid.UUID, pepper: bytes | None = None) -> str:
    raw = _u32(_h(pepper or settings.proof_pepper_bytes, f"lm1|pickup|{claim_id}"))
    return f"{raw % 1_000_000:06d}"


def account_code(code_id: uuid.UUID) -> str:
    """Six digits for sign-up and password reset, derived in the same way."""
    return f"{_u32(_h(settings.proof_pepper_bytes, f'lm1|account|{code_id}')) % 1_000_000:06d}"


def live_number(key: bytes, step: int) -> str:
    return str(_u32(_h(key, f"lm1|num|{step}")) % 9000 + 1000)


def tiles(key: bytes, step: int) -> list[str]:
    """Nine numbers, one per first digit, so a changing decoy cannot betray the answer."""
    real = live_number(key, step)
    return [
        real if real[0] == str(d) else str(d * 1000 + _u32(_h(key, f"lm1|tile|{step}|{d}")) % 1000)
        for d in range(1, 10)
    ]


def qr_mac(key: bytes, step: int) -> bytes:
    return _h(key, f"lm1|qr|{step}")[:10]


def qr_body(
    kid: int, claim_id: uuid.UUID, listing_id: uuid.UUID, quantity: int, hold_expires_unix: int
) -> bytes:
    numbers = struct.pack(">HI", quantity, hold_expires_unix)
    return bytes([1, kid]) + claim_id.bytes + listing_id.bytes + numbers


@lru_cache(maxsize=4)
def _signer(seed: bytes) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(seed)


def public_key(seed: bytes | None = None) -> bytes:
    signer = _signer(seed or settings.qr_signing_key_bytes)
    return signer.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def qr_token(body: bytes, seed: bytes | None = None) -> bytes:
    return body + _signer(seed or settings.qr_signing_key_bytes).sign(b"lm1|claim|" + body)


def qr_text(token: bytes, key: bytes, step: int) -> str:
    raw = token + struct.pack(">I", step) + qr_mac(key, step)
    return "LM1:" + base64.b32encode(raw).rstrip(b"=").decode("ascii")


@dataclass(frozen=True)
class ParsedQr:
    kid: int
    claim_id: uuid.UUID
    listing_id: uuid.UUID
    quantity: int
    hold_expires_unix: int
    step: int
    mac: bytes


def parse_qr(text: str, *, kid: int | None = None, seed: bytes | None = None) -> ParsedQr | None:
    """The content of a genuine QR text, or None when it is not ours or was altered."""
    if not _QR_TEXT.match(text):
        return None
    try:
        raw = base64.b32decode(text[4:] + "===")
    except binascii.Error:
        return None
    # 189 characters carry one spare bit; a changed last character must not pass.
    if base64.b32encode(raw).rstrip(b"=").decode("ascii") != text[4:]:
        return None
    body, signature = raw[:_BODY_BYTES], raw[_BODY_BYTES:_TOKEN_BYTES]
    expected_kid = kid if kid is not None else settings.qr_signing_kid
    if body[0] != 1 or body[1] != expected_kid:
        return None
    try:
        signer = _signer(seed or settings.qr_signing_key_bytes)
        signer.public_key().verify(signature, b"lm1|claim|" + body)
    except InvalidSignature:
        return None
    quantity, hold = struct.unpack(">HI", body[34:40])
    return ParsedQr(
        kid=body[1],
        claim_id=uuid.UUID(bytes=body[2:18]),
        listing_id=uuid.UUID(bytes=body[18:34]),
        quantity=quantity,
        hold_expires_unix=hold,
        step=int.from_bytes(raw[104:108], "big"),
        mac=raw[108:118],
    )


def qr_is_fresh(parsed: ParsedQr, key: bytes, now_step: int) -> bool:
    """True when the receiver's phone drew this picture within the last minutes."""
    return abs(parsed.step - now_step) <= STEP_TOLERANCE and hmac.compare_digest(
        parsed.mac, qr_mac(key, parsed.step)
    )


def same_code(given: str, expected: str) -> bool:
    return hmac.compare_digest(given.encode(), expected.encode())
