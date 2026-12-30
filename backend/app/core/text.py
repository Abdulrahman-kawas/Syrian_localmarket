"""Digits and phone numbers the way people in Syria type them."""

from __future__ import annotations

import re

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_E164 = re.compile(r"^\+[1-9]\d{7,14}$")
# Area codes 11 to 53, then six or seven digits.
_SYRIAN_LANDLINE = re.compile(r"^(?:(?:\+|00)?963|0)([1-5]\d{7,8})$")
_SYRIAN_MOBILE = re.compile(r"^\+9639\d{8}$")


def ascii_digits(text: str) -> str:
    """Arabic and Persian digits become 0-9; everything else is untouched."""
    return text.translate(_DIGITS)


def _compact(text: str) -> str:
    return re.sub(r"[\s().\-\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", ascii_digits(text))


def normalize_landline(text: str) -> str | None:
    """E.164 form of a Syrian landline such as ``011 222 3344`` or ``+963 21 555 1234``."""
    match = _SYRIAN_LANDLINE.match(_compact(text))
    return f"+963{match[1]}" if match else None


def normalize_phone(text: str) -> str | None:
    """E.164 form of a phone number, or None when it cannot be one.

    ``0944 000 000``, ``963944000000``, ``00963944000000`` and ``+963944000000`` are the
    same number.
    """
    digits = _compact(text)
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    elif digits.startswith("09") and len(digits) == 10:
        digits = "+963" + digits[1:]
    elif digits.startswith("963"):
        digits = "+" + digits
    if not _E164.match(digits):
        return None
    if digits.startswith("+963") and not (_SYRIAN_MOBILE.match(digits) or len(digits) == 12):
        return None
    return digits
