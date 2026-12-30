"""UUIDv7 identifiers (RFC 9562).

Time-ordered ids keep every primary-key index append-only, which random UUIDs do not.
Python 3.14 has ``uuid.uuid7``; this project targets 3.12.
"""

from __future__ import annotations

import secrets
import time
import uuid


def uuid7() -> uuid.UUID:
    """48-bit milliseconds, 12 bits of sub-millisecond time, 62 random bits."""
    ns = time.time_ns()
    millis, rest = divmod(ns, 1_000_000)
    fraction = (rest << 12) // 1_000_000
    value = (millis & 0xFFFF_FFFF_FFFF) << 80
    value |= 0x7 << 76
    value |= fraction << 64
    value |= 0b10 << 62
    value |= secrets.randbits(62)
    return uuid.UUID(int=value)
