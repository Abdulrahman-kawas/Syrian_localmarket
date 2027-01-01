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


# Also with spaces, dots or dashes in between, as people write phone numbers.
_LONG_NUMBER = re.compile(r"\d(?:[\s.\-_/()]*\d){4,}")


def has_long_number(text: str) -> bool:
    """Five or more digits in a row: a phone or card number rather than an amount."""
    return _LONG_NUMBER.search(ascii_digits(text)) is not None


def without_long_numbers(text: str) -> str:
    """The text without them, so that no phone number is collected with a title."""
    kept, place = [], 0
    for match in _LONG_NUMBER.finditer(ascii_digits(text)):  # same length as ``text``
        kept.append(text[place : match.start()])
        place = match.end()
    return " ".join(" ".join([*kept, text[place:]]).split())


def is_card_number(text: str) -> bool:
    """Sixteen digits of the two big card companies whose check digit is right."""
    number = _compact(text)
    if not re.fullmatch(r"4\d{15}|5[1-5]\d{14}|2[2-7]\d{14}", number):
        return False
    twice = (sum(divmod(int(d) * 2, 10)) for d in number[-2::-2])
    return (sum(int(d) for d in number[-1::-2]) + sum(twice)) % 10 == 0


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
