"""Cursor pages: ``{"items": [...], "next_cursor": ..., "has_more": ...}``."""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import Query
from pydantic import BaseModel

from app.core.errors import invalid


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None
    has_more: bool


Limit = Annotated[int, Query(ge=1, le=50)]
Cursor = Annotated[str | None, Query(max_length=500)]


def encode_cursor(*values: Any) -> str:
    raw = json.dumps(values, separators=(",", ":"), default=str).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def decode_cursor(cursor: str | None, *kinds: type) -> tuple[Any, ...] | None:
    """The values behind a cursor, checked against the types this list expects."""
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        values = json.loads(raw)
        if not isinstance(values, list) or len(values) != len(kinds):
            raise ValueError
        parsed = []
        for kind, value in zip(kinds, values, strict=True):
            read = getattr(kind, "fromisoformat", kind)
            parsed.append(read(value))
        return tuple(parsed)
    except (binascii.Error, ValueError, TypeError, UnicodeDecodeError):
        raise invalid("cursor", "not a cursor of this list") from None


def page[T](rows: Sequence[T], limit: int, cursor_of: Any) -> dict[str, Any]:
    """Build a page from ``limit + 1`` rows."""
    more = len(rows) > limit
    shown = rows[:limit]
    return {
        "items": shown,
        "has_more": more,
        "next_cursor": cursor_of(shown[-1]) if more and shown else None,
    }
