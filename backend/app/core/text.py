"""Digits and phone numbers the way people in Syria type them."""

from __future__ import annotations

import re

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_E164 = re.compile(r"^\+[1-9]\d{7,14}$")
_SYRIAN_MOBILE = re.compile(r"^\+9639\d{8}$")


def ascii_digits(text: str) -> str:
    """Arabic and Persian digits become 0-9; everything else is untouched."""
    return text.translate(_DIGITS)


def normalize_phone(text: str) -> str | None:
    """E.164 form of a phone number, or None when it cannot be one.

    ``0944 000 000``, ``963944000000``, ``00963944000000`` and ``+963944000000`` are the
    same number.
    """
    digits = re.sub(r"[\s().\-\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", ascii_digits(text))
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
