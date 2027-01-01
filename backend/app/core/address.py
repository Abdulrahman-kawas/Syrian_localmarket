"""An address in parts, and the one line it makes (contract 19.1)."""

from __future__ import annotations

from collections.abc import Mapping

from app.core.arabic import phrase
from app.core.text import ascii_digits

LINE_LENGTH = 300
KEY_LENGTH = 100
# The word "street", which people write or leave out. Other words, such as "highway", are
# part of the name.
_STREET = {"شارع", "street", "st"}


def line(parts: Mapping[str, str | None]) -> str | None:
    """Street, building, floor, landmark, quarter, for clients that show one line."""
    words = [
        parts.get("street"),
        _numbered("بناء", parts.get("building")),
        _numbered("طابق", parts.get("floor")),
        parts.get("landmark"),
        parts.get("quarter"),
    ]
    whole = "، ".join(word for word in words if word)
    if len(whole) > LINE_LENGTH:  # every part at its longest: the quarter is on the map
        whole = "، ".join(word for word in words[:-1] if word)
    return whole[:LINE_LENGTH] or None


def _numbered(word: str, part: str | None) -> str | None:
    """12 becomes "building 12"; what already has words stays as it is."""
    return f"{word} {part}" if part and ascii_digits(part)[0].isdigit() else part


def street_key(name: str | None) -> str | None:
    """Two spellings of one street give the same key, with or without the word "street"."""
    words = phrase(name or "").split()
    bare = [word for word in words if word not in _STREET] or words
    return " ".join(bare)[:KEY_LENGTH] or None
