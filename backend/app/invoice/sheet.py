"""The sheet itself: one page of A4, in Arabic from the right or in English from the left.

It is drawn from what was written down when the invoice was made (``Invoice.content``) and
from nothing else, so that the same invoice always looks the same.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

import segno
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.core.clock import LOCAL_TZ
from app.invoice import words

_FONTS = Path(__file__).parent / "fonts"
_WIDTH, _HEIGHT, _EDGE = 210.0, 297.0, 17.0
_INNER = _WIDTH - 2 * _EDGE

Colour = tuple[int, int, int]
GREEN: Colour = (11, 90, 70)
GOLD: Colour = (184, 139, 58)
INK: Colour = (27, 43, 38)
SOFT: Colour = (98, 115, 109)
LINE: Colour = (214, 225, 219)
PALE: Colour = (243, 247, 244)
RUST: Colour = (150, 72, 52)

_AR = {
    "invoice": "فاتورة",
    "receipt": "وصل استلام",
    "number": "الرقم",
    "date": "التاريخ",
    "record": "سجل التسليم",
    "register_no": "السجل التجاري",
    "tax_no": "الرقم الضريبي",
    "phone": "هاتف",
    "home": "من بيت",
    "to": "إلى",
    "handed": "التسليم",
    "arrived": "وصول المبلغ",
    "paid": "الدفع",
    "pickup": "استلام باليد",
    "delivery": "توصيل إلى العنوان",
    "third": "استلام من مكان ثالث",
    "shipping": "شحن مع {company}",
    "for_others": "حصص مدفوعة لغيره",
    "cash": "نقداً عند الاستلام",
    "hand": "نقداً",
    "sham_cash": "شام كاش",
    "bank": "حوالة مصرفية",
    "other": "تحويل",
    "received": "استلمه البائع",
    "ref": "رقم العملية",
    "what": "البيان",
    "quantity": "الكمية",
    "unit": "الوحدة",
    "usual": "السعر العادي",
    "price": "سعر الوحدة",
    "amount": "المجموع",
    "goods": "المجموع بالسعر العادي",
    "less": "التخفيض",
    "fee": "أجرة التوصيل",
    "total": "الإجمالي",
    "words": "المبلغ كتابةً",
    "stamp": "الختم والتوقيع",
    "void": "ملغاة",
    "sample": "نموذج",
    "voided": "أُلغيت في {date}",
    "disputed": "قال أحد الطرفين إن التسليم لم يتم.",
    "returned": "رجع المبلغ إلى من دفعه.",
    "check": "للتحقق من هذا المستند امسح المربع، أو اكتب الرمز في الموقع.",
    "foot": "كُتب إلكترونياً من سجل التسليم في لمّة. الدفع يتم مباشرة بين الطرفين.",
    "brand": "لمّة",
    "pound": "{n} ل.س",
    "comma": "، ",
    "portion": "حصة",
}
_EN = {
    "invoice": "Invoice",
    "receipt": "Receipt",
    "number": "Number",
    "date": "Date",
    "record": "Handover record",
    "register_no": "Commercial register",
    "tax_no": "Tax number",
    "phone": "Phone",
    "home": "From a home",
    "to": "To",
    "handed": "Handover",
    "arrived": "Money received",
    "paid": "Payment",
    "pickup": "Picked up",
    "delivery": "Delivered to the address",
    "third": "Picked up at a third place",
    "shipping": "Shipped with {company}",
    "for_others": "Portions paid for others",
    "cash": "Cash at the handover",
    "hand": "Cash",
    "sham_cash": "Sham Cash",
    "bank": "Bank transfer",
    "other": "Transfer",
    "received": "Received by the seller",
    "ref": "Reference",
    "what": "Description",
    "quantity": "Quantity",
    "unit": "Unit",
    "usual": "Usual price",
    "price": "Unit price",
    "amount": "Amount",
    "goods": "Total at the usual price",
    "less": "Discount",
    "fee": "Delivery fee",
    "total": "Total",
    "words": "Amount in words",
    "stamp": "Stamp and signature",
    "void": "VOID",
    "sample": "SAMPLE",
    "voided": "Voided on {date}",
    "disputed": "One side said that the handover did not take place.",
    "returned": "The money went back to whoever paid.",
    "check": "To check this document, scan the square or type the code on the website.",
    "foot": "Written electronically from the handover record in Lamma."
    " Payment is made directly between the two sides.",
    "brand": "Lamma",
    "pound": "SYP {n}",
    "comma": ", ",
    "portion": "portion",
}
# The units of the website's list (website/market/units.js). Any other one stays as typed.
_UNITS = {
    "حصة": "portion",
    "كيلو": "kilo",
    "نص كيلو": "half kilo",
    "ليتر": "litre",
    "ربطة": "bundle",
    "كيس": "bag",
    "علبة": "tub",
    "صندوق": "box",
    "قطعة": "piece",
    "وجبة": "meal",
    "صينية": "tray",
    "سندويشة": "sandwich",
    "رغيف": "loaf",
    "باقة": "bunch",
    "دزينة": "dozen",
}
_MONTHS = {
    "ar": [
        "كانون الثاني",
        "شباط",
        "آذار",
        "نيسان",
        "أيار",
        "حزيران",
        "تموز",
        "آب",
        "أيلول",
        "تشرين الأول",
        "تشرين الثاني",
        "كانون الأول",
    ],
    "en": [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ],
}


@dataclass(frozen=True)
class Paper:
    """All that stands on the sheet and is not in ``content``."""

    document: str  # invoice, or receipt when somebody gives from home
    number: str
    code: str
    link: str
    total: Decimal
    issued_at: datetime
    voided_at: datetime | None
    void_reason: str | None
    # Only the two on the website, for people to see what one looks like.
    sample: bool = False


_DIRECTIONS = "\u2066\u2068\u2069"


def _apart(number: str) -> str:
    """A number with spaces or dashes in it stays in one piece between Arabic words."""
    return f"\u2066{number}\u2069"


def _typed(words: str) -> str:
    """Something a person wrote, in whichever direction it begins."""
    return f"\u2068{words}\u2069"


def _plain(amount: Decimal) -> str:
    cents = amount.quantize(Decimal("0.01"), ROUND_HALF_UP)
    return f"{cents:,.0f}" if cents == cents.to_integral_value() else f"{cents:,.2f}"


class _Sheet(FPDF):
    """Places are counted from the side where reading starts."""

    def __init__(self, lang: str) -> None:
        super().__init__(unit="mm", format="A4")
        self.lang = lang
        self.rtl = lang == "ar"
        self.say = _AR if self.rtl else _EN
        self.set_auto_page_break(False)
        self.set_margins(0, 0, 0)
        self.c_margin = 0
        for weight, file in (("", "regular.ttf"), ("B", "semibold.ttf")):
            self.add_font("Plex", weight, str(_FONTS / file))
        self.set_text_shaping(True, direction="rtl" if self.rtl else "ltr")
        self.add_page()

    def left(self, start: float, width: float) -> float:
        return _WIDTH - start - width if self.rtl else start

    def put(
        self,
        start: float,
        y: float,
        width: float,
        text: str,
        *,
        size: float = 9.5,
        bold: bool = False,
        colour: Colour = INK,
        end: bool = False,
        middle: bool = False,
        lines: int = 1,
    ) -> float:
        """Text in a box, cut when it needs more lines than given. Returns where it ends."""
        self.set_font("Plex", "B" if bold else "", size)
        self.set_text_color(*colour)
        text = self._known(text)
        high = size * 0.56
        shown = self._rows(width, high, text) if text else []
        if len(shown) > lines:
            shown = shown[:lines]
            shown[-1] = f"{shown[-1].rstrip()}…"
        align = "C" if middle else ("L" if self.rtl == end else "R")
        for row in shown:
            self.set_xy(self.left(start, width), y)
            self.cell(width, high, row, align=align, new_x=XPos.LEFT, new_y=YPos.NEXT)
            y += high
        return y

    def _known(self, text: str) -> str:
        """Without what the font cannot draw, such as little pictures in a title."""
        assert self.current_font
        cmap = self.current_font.cmap  # type: ignore[union-attr]
        kept = "".join(c for c in text if ord(c) in cmap or c in _DIRECTIONS)
        kept = " ".join(kept.split())
        return kept or ("—" if text.strip() else "")

    def _rows(self, width: float, high: float, text: str) -> list[str]:
        rows = self.multi_cell(width, high, text, dry_run=True, output="LINES")
        return [str(row) for row in rows]  # type: ignore[union-attr]

    def rule(self, start: float, y: float, width: float, colour: Colour, thick: float) -> None:
        self.set_draw_color(*colour)
        self.set_line_width(thick)
        x = self.left(start, width)
        self.line(x, y, x + width, y)

    def box(self, start: float, y: float, width: float, height: float, colour: Colour) -> None:
        self.set_fill_color(*colour)
        x = self.left(start, width)
        self.rect(x, y, width, height, style="F", round_corners=True, corner_radius=2)

    def money(self, amount: Decimal) -> str:
        return self.say["pound"].format(n=_plain(amount))

    def day(self, moment: datetime, *, hour: bool = False) -> str:
        at = moment.astimezone(LOCAL_TZ)
        day = f"{at.day} {_MONTHS[self.lang][at.month - 1]} {at.year}"
        return f"{day}{self.say['comma']}{at:%H:%M}" if hour else day

    def ornament(self, y: float) -> None:
        """A row of eight-pointed stars, as faint as on the website."""
        self.set_draw_color(*LINE)
        self.set_line_width(0.22)
        step, size = 8.0, 2.5
        for n in range(int(_WIDTH / step) + 2):
            x = n * step
            with self.local_context():
                self.rect(x - size, y - size, 2 * size, 2 * size)
            with self.rotation(45, x, y):
                self.rect(x - size, y - size, 2 * size, 2 * size)
            self.line(x + size * 1.414, y, x + step - size * 1.414, y)


def draw(content: dict[str, Any], paper: Paper, lang: str) -> bytes:
    sheet = _Sheet(lang)
    say = sheet.say
    seller, buyer = content["seller"], content["buyer"]
    title = f"{say[paper.document]} {paper.number}"
    sheet.set_title(title)
    sheet.set_author(seller["name"])
    sheet.set_creator(say["brand"])
    sheet.set_lang(lang)
    sheet.set_creation_date(paper.issued_at)

    _head(sheet, seller, paper)
    y = _facts(sheet, content, buyer, paper, 72)
    y = _lines(sheet, content["lines"], y + 9)
    y = _sums(sheet, content, paper, y + 5)
    if paper.voided_at:
        _void(sheet, paper, y + 4)
    if paper.sample:
        _across(sheet, say["sample"], GREEN)
    _foot(sheet, seller, paper)
    out = io.BytesIO()
    sheet.output(out)
    return out.getvalue()


def _head(sheet: _Sheet, seller: dict[str, Any], paper: Paper) -> None:
    say = sheet.say
    sheet.set_fill_color(*GREEN)
    sheet.rect(0, 0, _WIDTH, 2.6, style="F")
    sheet.set_fill_color(*GOLD)
    sheet.rect(0, 2.6, _WIDTH, 0.5, style="F")
    sheet.ornament(10)

    y = sheet.put(_EDGE, 20, 100, seller["name"], size=18, bold=True, colour=GREEN, lines=2)
    typed = _typed(seller["address_note"]) if seller["address_note"] else None
    about = [say["comma"].join(filter(None, (typed, seller["area"][sheet.lang])))]
    for key in ("phone", "register_no", "tax_no"):
        if seller.get(key):
            about.append(f"{say[key]}: {_apart(seller[key])}")
    y += 1.5
    for line in filter(None, about):
        y = sheet.put(_EDGE, y, 100, line, size=9, colour=SOFT, lines=2) + 0.6

    start, width = _WIDTH - _EDGE - 66, 66.0
    y = sheet.put(start, 19, width, say[paper.document], size=24, bold=True, end=True) + 2
    for key, value in (
        ("number", paper.number),
        ("date", sheet.day(paper.issued_at)),
    ):
        sheet.put(start, y, 26, say[key], size=9.5, colour=SOFT)
        sheet.put(start + 20, y, width - 20, value, size=9.5, bold=True, end=True)
        y += 6.2
        sheet.rule(start, y - 0.5, width, LINE, 0.2)


def _facts(
    sheet: _Sheet, content: dict[str, Any], buyer: dict[str, Any], paper: Paper, y: float
) -> float:
    """To whom, how it was handed over, how it was paid."""
    say = sheet.say
    gap = 4.0
    width = (_INNER - 2 * gap) / 3
    who = [buyer["name"]]
    if buyer.get("tax_no"):
        who.append(f"{say['tax_no']}: {_apart(buyer['tax_no'])}")
    handed = datetime.fromisoformat(content["at"])
    blocks = (
        ("to", who),
        (
            "arrived" if content["way"] == "for_others" else "handed",
            [
                sheet.day(handed, hour=True),
                say[content["way"]].format(company=(content.get("company") or {}).get(sheet.lang)),
                f"{say['record']}: {_apart(content['record_no'])}" if content["record_no"] else "",
            ],
        ),
        (
            "paid",
            [
                say[content["pay"]],
                f"{say['ref']}: {_apart(content['pay_ref'])}" if content["pay_ref"] else "",
            ],
        ),
    )
    high = 27.0
    for n, (key, lines) in enumerate(blocks):
        start = _EDGE + n * (width + gap)
        sheet.box(start, y, width, high, PALE)
        sheet.put(start + 4, y + 3.4, width - 8, say[key], size=8, colour=SOFT)
        at = y + 9
        for k, line in enumerate(filter(None, lines)):
            bold = k == 0
            size = 10.5 if bold else 8.5
            at = sheet.put(
                start + 4, at, width - 8, line, size=size, bold=bold, lines=2 if bold else 1
            )
            at += 0.8
    return y + high


def _lines(sheet: _Sheet, lines: list[dict[str, Any]], y: float) -> float:
    say = sheet.say
    usual = any(line.get("list_price") for line in lines)
    columns = [("what", 62.0), ("quantity", 20.0), ("unit", 24.0)]
    columns += [("usual", 23.0)] if usual else []
    columns += [("price", 23.0), ("amount", 24.0)]
    spare = _INNER - sum(width for _, width in columns)
    columns[0] = ("what", columns[0][1] + spare)

    sheet.box(_EDGE, y, _INNER, 9, GREEN)
    start = _EDGE
    for key, width in columns:
        first = key == "what"
        place = {"end": key == "amount", "middle": not first and key != "amount"}
        sheet.put(
            start + (4 if first else 0),
            y + 2.1,
            width - (4 if first or key == "amount" else 0),
            say[key],
            size=8.5,
            bold=True,
            colour=(255, 255, 255),
            **place,
        )
        start += width
    y += 11.5
    for line in lines:
        unit = line.get("unit") or say["portion"]
        if sheet.lang == "en":
            unit = _UNITS.get(unit, unit)
        cells = {
            "what": line["title"],
            "quantity": f"{line['quantity']:,}",
            "unit": unit,
            "usual": _plain(Decimal(line["list_price"])) if line.get("list_price") else "",
            "price": _plain(Decimal(line["unit_price"])),
            "amount": _plain(Decimal(line["amount"])),
        }
        start, low = _EDGE, y
        for key, width in columns:
            first = key == "what"
            low = max(
                low,
                sheet.put(
                    start + (4 if first else 0),
                    y,
                    width - (4 if first or key == "amount" else 1),
                    cells[key],
                    size=10,
                    bold=key in ("what", "amount"),
                    colour=SOFT if key == "usual" else INK,
                    end=key == "amount",
                    middle=not first and key != "amount",
                    lines=3 if first else 2,
                ),
            )
            start += width
        y = low + 2.5
        sheet.rule(_EDGE, y, _INNER, LINE, 0.25)
        y += 2.5
    return y


def _sums(sheet: _Sheet, content: dict[str, Any], paper: Paper, y: float) -> float:
    say = sheet.say
    lines = content["lines"]
    goods = sum((Decimal(line["amount"]) for line in lines), Decimal(0))
    usual = sum(
        (
            (
                Decimal(line["list_price"]) * line["quantity"]
                if line.get("list_price")
                else Decimal(line["amount"])
            )
            for line in lines
        ),
        Decimal(0),
    )
    rows: list[tuple[str, str]] = []
    if usual > goods:
        percent = int((1 - goods / usual) * 100)
        rows.append((say["goods"], sheet.money(usual)))
        rows.append(
            (f"{say['less']} {_apart(f'{percent}%')}", f"\u2212 {sheet.money(usual - goods)}")
        )
    fee = Decimal(content.get("delivery_fee") or 0)
    if fee:
        rows.append((say["fee"], sheet.money(fee)))
    width = 84.0
    start = _WIDTH - _EDGE - width
    top = y
    for label, value in rows:
        sheet.put(start, y, 50, label, size=9.5, colour=SOFT)
        sheet.put(start + 40, y, width - 44, value, size=9.5, end=True)
        y += 7
    y += 1
    sheet.box(start, y, width, 14, PALE)
    sheet.put(start + 4, y + 4, 36, say["total"], size=11, bold=True)
    sheet.put(
        start + 34,
        y + 3,
        width - 38,
        sheet.money(paper.total),
        size=15,
        bold=True,
        colour=GREEN,
        end=True,
    )
    y += 17
    spelled = words.arabic(paper.total) if sheet.rtl else words.english(paper.total)
    sheet.put(_EDGE, top, 76, say["words"], size=8, colour=SOFT)
    sheet.put(_EDGE, top + 5.5, 78, spelled, size=10, bold=True, lines=4)
    return y


def _across(sheet: _Sheet, word: str, colour: Colour) -> None:
    """Over the middle of the page, so that nobody takes it for a good one."""
    sheet.set_font("Plex", "B", 96)
    wide = sheet.get_string_width(word)
    with sheet.local_context(fill_opacity=0.16, stroke_opacity=0.5), sheet.rotation(24, 105, 135):
        sheet.set_text_color(*colour)
        sheet.set_xy(105 - wide / 2, 115)
        sheet.cell(wide, 40, word, align="C")


def _void(sheet: _Sheet, paper: Paper, y: float) -> None:
    say = sheet.say
    assert paper.voided_at and paper.void_reason
    _across(sheet, say["void"], RUST)
    said = say["voided"].format(date=sheet.day(paper.voided_at))
    sheet.put(_EDGE, y, _INNER, said, size=10, bold=True, colour=RUST)
    sheet.put(_EDGE, y + 6, _INNER, say[paper.void_reason], size=9.5, colour=RUST, lines=2)


def _foot(sheet: _Sheet, seller: dict[str, Any], paper: Paper) -> None:
    say = sheet.say
    y = 226.0
    if seller["shop"]:
        width = 62.0
        start = _WIDTH - _EDGE - width
        sheet.put(start, y, width, say["stamp"], size=8.5, colour=SOFT, middle=True)
        sheet.set_dash_pattern(dash=1.2, gap=1.2)
        sheet.rule(start, y + 31, width, SOFT, 0.25)
        sheet.set_dash_pattern()

    size = 27.0
    _square(sheet, paper.link, sheet.left(_EDGE, size), y + 2, size)
    sheet.put(_EDGE + size + 5, y + 6, 54, say["check"], size=8.5, colour=SOFT, lines=4)
    sheet.set_text_shaping(False)
    sheet.set_font("Plex", "B", 9)
    sheet.set_text_color(*INK)
    sheet.set_xy(sheet.left(_EDGE + size + 5, 54), y + 23)
    sheet.cell(54, 5, _spaced(paper.code), align="R" if sheet.rtl else "L")
    sheet.set_text_shaping(True, direction="rtl" if sheet.rtl else "ltr")

    sheet.ornament(268)
    sheet.rule(_EDGE, 276, _INNER, GOLD, 0.35)
    sheet.put(_EDGE, 279, 140, say["foot"], size=7.5, colour=SOFT, lines=2)
    sheet.put(
        _WIDTH - _EDGE - 34, 278, 34, say["brand"], size=13, bold=True, colour=GREEN, end=True
    )


def _spaced(code: str) -> str:
    return " ".join(code[n : n + 4] for n in range(0, len(code), 4))


def _square(sheet: _Sheet, text: str, x: float, y: float, size: float) -> None:
    """The QR code, drawn and not as a picture: sharp on every printer."""
    rows = [list(row) for row in _modules(text)]
    step = size / len(rows)
    sheet.set_fill_color(*INK)
    for n, row in enumerate(rows):
        begun = None
        for k, dark in enumerate([*row, 0]):
            if dark and begun is None:
                begun = k
            elif not dark and begun is not None:
                # A hair wider, so that no white line shows between two rows.
                sheet.rect(
                    x + begun * step, y + n * step, (k - begun) * step, step + 0.02, style="F"
                )
                begun = None


@lru_cache(maxsize=64)
def _modules(text: str) -> tuple[bytes, ...]:
    return tuple(bytes(row) for row in segno.make(text, error="m", micro=False).matrix)


__all__ = ["Paper", "draw"]
