"""An amount written out, as an invoice has it: "فقط ألف ومئتان وستون ليرة سورية لا غير"."""

from __future__ import annotations

from decimal import Decimal

# After ليرة, which is feminine; and after ألف, مليون or قرش, which are not.
_HER = (
    "",
    "واحدة",
    "اثنتان",
    "ثلاث",
    "أربع",
    "خمس",
    "ست",
    "سبع",
    "ثماني",
    "تسع",
    "عشر",
    "إحدى عشرة",
    "اثنتا عشرة",
    "ثلاث عشرة",
    "أربع عشرة",
    "خمس عشرة",
    "ست عشرة",
    "سبع عشرة",
    "ثماني عشرة",
    "تسع عشرة",
)
_HIS = (
    "",
    "واحد",
    "اثنان",
    "ثلاثة",
    "أربعة",
    "خمسة",
    "ستة",
    "سبعة",
    "ثمانية",
    "تسعة",
    "عشرة",
    "أحد عشر",
    "اثنا عشر",
    "ثلاثة عشر",
    "أربعة عشر",
    "خمسة عشر",
    "ستة عشر",
    "سبعة عشر",
    "ثمانية عشر",
    "تسعة عشر",
)
_TENS = ("", "", "عشرون", "ثلاثون", "أربعون", "خمسون", "ستون", "سبعون", "ثمانون", "تسعون")
_HUNDREDS = (
    "",
    "مئة",
    "مئتان",
    "ثلاثمئة",
    "أربعمئة",
    "خمسمئة",
    "ستمئة",
    "سبعمئة",
    "ثمانمئة",
    "تسعمئة",
)
# One, two, three to ten, more.
_GROUPS = (
    (10**9, ("مليار", "ملياران", "مليارات", "ملياراً")),
    (10**6, ("مليون", "مليونان", "ملايين", "مليوناً")),
    (10**3, ("ألف", "ألفان", "آلاف", "ألفاً")),
)
_LIRA = ("ليرة سورية واحدة", "ليرتان سوريتان", "ليرات سورية", "ليرة سورية")
_QIRSH = ("قرش واحد", "قرشان", "قروش", "قرشاً")


def _below_thousand(n: int, ones: tuple[str, ...]) -> str:
    hundreds, rest = divmod(n, 100)
    parts = [_HUNDREDS[hundreds]]
    if rest < 20:
        parts.append(ones[rest])
    else:
        tens, one = divmod(rest, 10)
        # "إحدى وعشرون", not "واحدة وعشرون".
        first = "إحدى" if one == 1 and ones is _HER else ones[one]
        parts += [first, _TENS[tens]]
    return " و".join(part for part in parts if part)


def _before(words: str, noun: str) -> str:
    """ "مئتان", "ألفان" and "ألفاً" lose their end right before what they count."""
    if words.rsplit(" و", 1)[-1] in _DUALS:
        words = words[:-1]
    return f"{words.removesuffix('اً')} {noun}"


_DUALS = {"مئتان", *(names[1] for _, names in _GROUPS)}


def _counted(n: int, ones: tuple[str, ...], names: tuple[str, str, str, str]) -> str:
    if n <= 2:
        return names[n - 1]
    rest = n % 100
    if rest <= 2:  # مئة ألف, مئة ليرة
        noun = names[0].removesuffix(" واحدة").removesuffix(" واحد")
    else:
        noun = names[2] if rest <= 10 else names[3]
    return _before(_number(n, ones), noun)


def _number(n: int, ones: tuple[str, ...]) -> str:
    parts = []
    for size, names in _GROUPS:
        count, n = divmod(n, size)
        if count:
            parts.append(_counted(count, _HIS, names))
    if n:
        parts.append(_below_thousand(n, ones))
    return " و".join(parts)


def arabic(amount: Decimal) -> str:
    lira, qirsh = divmod(int(amount * 100), 100)
    parts = []
    if lira:
        parts.append(_counted(lira, _HER, _LIRA))
    if qirsh:
        parts.append(_counted(qirsh, _HIS, _QIRSH))
    return f"فقط {' و'.join(parts) or 'صفر'} لا غير"


# --- English ------------------------------------------------------------------
_ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TIES = ["-", "-", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _english(n: int) -> str:
    for size, name in ((10**9, "billion"), (10**6, "million"), (10**3, "thousand")):
        if n >= size:
            count, rest = divmod(n, size)
            link = " and " if 0 < rest < 100 else " "
            return f"{_english(count)} {name}{link + _english(rest) if rest else ''}"
    if n >= 100:
        count, rest = divmod(n, 100)
        return f"{_ONES[count]} hundred{' and ' + _english(rest) if rest else ''}"
    if n >= 20:
        ten, one = divmod(n, 10)
        return _TIES[ten] + (f"-{_ONES[one]}" if one else "")
    return _ONES[n]


def english(amount: Decimal) -> str:
    lira, qirsh = divmod(int(amount * 100), 100)
    parts = []
    if lira or not qirsh:
        parts.append(f"{_english(lira)} Syrian pound{'' if lira == 1 else 's'}")
    if qirsh:
        parts.append(f"{_english(qirsh)} piastre{'' if qirsh == 1 else 's'}")
    said = " and ".join(parts)
    return f"{said[0].upper()}{said[1:]} only"


__all__ = ["arabic", "english"]
