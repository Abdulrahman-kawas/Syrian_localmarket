"""What administrators see of the market, and what may leave the house (contract 14.5).

``overview`` is a screen for administrators and may show the running month. ``export`` is
for others: whole, closed months only, and never a figure that one giver stands behind.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.core.errors import invalid
from app.models import MarketFact, MarketGroup, MarketMonth, Product, SearchFact, User
from app.services.audit import audit
from app.services.market import month_after
from app.services.products import describe

MOST_ROWS = 50
LONGEST_RANGE = timedelta(days=366)
# A row stands on so many different givers and handovers, or it is not there.
MIN_GIVERS, MIN_HANDOVERS = 5, 10
_OTHER = "other"


def _check_range(since: date, until: date) -> None:
    if until < since:
        raise invalid("to", "before 'from'")
    if until - since > LONGEST_RANGE:
        raise invalid("to", f"at most {LONGEST_RANGE.days} days")


# --- For the screen -----------------------------------------------------------
_OFFERS = func.count().label("offers")
_QUANTITY = func.sum(MarketFact.quantity).label("quantity")
_HANDED = func.sum(MarketFact.handed).label("handed")
_HANDOVERS = func.sum(MarketFact.handovers).label("handovers")


def overview(
    db: Session, since: date, until: date, governorate: str | None, category: str | None
) -> dict[str, Any]:
    _check_range(since, until)
    wanted: list[ColumnElement[bool]] = [MarketFact.day.between(since, until)]
    if governorate:
        wanted.append(MarketFact.governorate == governorate)
    if category:
        wanted.append(MarketFact.category == category)
    by_day = db.execute(
        select(
            MarketFact.day,
            _OFFERS,
            func.count().filter(MarketFact.offer_type == "free").label("free_offers"),
            _QUANTITY,
            _HANDED,
        )
        .where(*wanted)
        .group_by(MarketFact.day)
        .order_by(MarketFact.day)
    ).all()
    place = (MarketFact.governorate, MarketFact.area_ar, MarketFact.area_en)
    by_area = db.execute(
        select(*place, _OFFERS, _QUANTITY, _HANDED)
        .where(*wanted)
        .group_by(*place)
        .order_by(_HANDED.desc(), _OFFERS.desc(), *place)
        .limit(MOST_ROWS)
    ).all()
    by_hour = db.execute(
        select(MarketFact.hour, _OFFERS, _HANDOVERS)
        .where(*wanted)
        .group_by(MarketFact.hour)
        .order_by(MarketFact.hour)
    ).all()
    return {
        "rows": sum(row.offers for row in by_day),
        "products": _by_products(db, wanted),
        "unmet_searches": _unmet_searches(db, since, until, governorate),
        "by_day": [row._asdict() for row in by_day],
        "by_area": [
            {
                "governorate": row.governorate,
                "area": {"name_ar": row.area_ar, "name_en": row.area_en},
                "offers": row.offers,
                "quantity": row.quantity,
                "handed": row.handed,
            }
            for row in by_area
        ],
        "by_hour": [row._asdict() for row in by_hour],
    }


def _by_products(db: Session, wanted: list[Any]) -> list[dict[str, Any]]:
    kind = (MarketFact.category, MarketFact.product_id)
    rows = db.execute(
        select(
            *kind,
            _OFFERS,
            _HANDOVERS,
            _QUANTITY,
            _HANDED,
            func.avg(MarketFact.price).label("price"),
            func.avg(MarketFact.discount_percent).label("discount"),
        )
        .where(*wanted)
        .group_by(*kind)
        .order_by(_HANDED.desc(), _OFFERS.desc(), *kind)
        .limit(MOST_ROWS)
    ).all()
    products = _products(db, [row.product_id for row in rows])
    return [
        {
            "product": describe(products[row.product_id]) if row.product_id else None,
            "category": row.category,
            "offers": row.offers,
            "handovers": row.handovers,
            "quantity": row.quantity,
            "handed": row.handed,
            "average_price": None if row.price is None else _money(row.price),
            "average_discount": None if row.discount is None else _half_up(row.discount),
        }
        for row in rows
    ]


def _unmet_searches(
    db: Session, since: date, until: date, governorate: str | None
) -> list[dict[str, Any]]:
    what = (SearchFact.words, SearchFact.governorate)
    unmet = func.sum(SearchFact.unmet).label("unmet")
    query = (
        select(*what, func.sum(SearchFact.asked).label("asked"), unmet)
        .where(SearchFact.day.between(since, until))
        .group_by(*what)
        .having(unmet > 0)
        .order_by(unmet.desc(), *what)
        .limit(MOST_ROWS)
    )
    if governorate:
        query = query.where(SearchFact.governorate == governorate)
    return [row._asdict() for row in db.execute(query)]


def _products(db: Session, ids: Iterable[Any]) -> dict[Any, Product]:
    wanted = {i for i in ids if i}
    return {row.id: row for row in db.scalars(select(Product).where(Product.id.in_(wanted)))}


def _half_up(value: Any) -> int:
    return int(Decimal(value).quantize(Decimal(1), ROUND_HALF_UP))


def _money(value: Any) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), ROUND_HALF_UP)


# --- To take away -------------------------------------------------------------
@dataclass(frozen=True)
class Group:
    """The figures of one row. Two added up give a careful estimate: at least as many
    givers as the larger one has, and at most the largest shares of both together."""

    offers: int = 0
    handovers: int = 0
    quantity: int = 0
    handed: int = 0
    priced: int = 0
    price_total: Decimal = Decimal(0)
    discount_total: int = 0
    givers: int = 0
    sellers: int = 0
    top_offers: int = 0
    top_handovers: int = 0
    top_quantity: int = 0
    top_handed: int = 0
    top_priced: int = 0

    def __add__(self, more: Group) -> Group:
        values = {f.name: getattr(self, f.name) + getattr(more, f.name) for f in fields(Group)}
        values["givers"] = max(self.givers, more.givers)
        values["sellers"] = max(self.sellers, more.sellers)
        return Group(**values)

    @property
    def safe(self) -> bool:
        """Nobody can be read out of any of its figures: enough givers and handovers, and
        no giver with more than half of the offers, handovers or quantities."""
        return (
            self.givers >= MIN_GIVERS
            and self.handovers >= MIN_HANDOVERS
            and all(
                2 * getattr(self, f"top_{name}") <= getattr(self, name)
                for name in ("offers", "handovers", "quantity", "handed")
            )
        )

    @property
    def price_is_safe(self) -> bool:
        return self.sellers >= MIN_GIVERS and 2 * self.top_priced <= self.priced


_Row = tuple[list[str], Group]


def hide_small(
    rows: Iterable[_Row], always: Group | None = None
) -> tuple[list[_Row], Group | None]:
    """The rows that may be shown, and all others added up, with ``always`` among them
    (None: there are no others).

    What is added up must be safe itself, or it could be found by subtracting the rows from
    a total: the smallest rows shown join it until it is. If that takes all of them, an
    empty ``Group`` is left, which has no figures.
    """
    shown: list[_Row] = []
    hidden = [always] if always else []
    for row in rows:
        if row[1].safe:
            shown.append(row)
        else:
            hidden.append(row[1])
    if not hidden:
        return shown, None
    rest = sum(hidden, Group())
    shown.sort(key=lambda row: (-row[1].handovers, row[0]))
    while shown and not rest.safe:
        rest += shown.pop()[1]
    return shown, rest if rest.safe else Group()


_FIGURES = (
    "offers",
    "handovers",
    "quantity_offered",
    "quantity_handed_over",
    "average_price",
    "average_discount_percent",
    "givers_at_least",
)
_STEPS = [first * 10**zeros for zeros in range(8) for first in (5, 10, 20)]


def _tens(value: int) -> int:
    return (value + 5) // 10 * 10


def _figures(group: Group) -> list[Any]:
    if not group.safe:
        return [""] * len(_FIGURES)
    average: list[Any] = ["", ""]
    if group.price_is_safe:
        average = [
            _money(group.price_total / group.priced),
            _half_up(Decimal(group.discount_total) / group.priced),
        ]
    return [
        _tens(group.offers),
        _tens(group.handovers),
        _tens(group.quantity),
        _tens(group.handed),
        *average,
        max(step for step in _STEPS if step <= group.givers),
    ]


_COLUMNS = {
    "product": ("category", "name_ar", "name_en"),
    "category": ("category",),
    "area": ("governorate", "area_ar", "area_en"),
    "day": ("day",),
}


def export(db: Session, admin: User, since: date, until: date, group: str) -> str:
    _check_range(since, until)
    closed = db.scalars(
        select(MarketMonth.month)
        .where(MarketMonth.month.between(since, until))
        .order_by(MarketMonth.month)
    )
    months = [month for month in closed if month_after(month) - timedelta(days=1) <= until]
    if not months:
        raise invalid("from", "no whole month in this range is closed yet")
    out = io.StringIO()
    # Excel only reads Arabic with this mark in front.
    out.write("\ufeff")
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(["month", *_COLUMNS[group], *_FIGURES])
    for month in months:
        for names, figures in _rows(db, month, group):
            writer.writerow([month.strftime("%Y-%m"), *map(_plain, names), *_figures(figures)])
    audit(db, admin, "market_export", "market", note=f"{group} {since} {until}")
    db.commit()
    return out.getvalue()


def _plain(name: str) -> str:
    """A name that a spreadsheet would take for a formula stays text."""
    return f"'{name}" if name.startswith(("=", "+", "-", "@", "\t", "\r")) else name


def _rows(db: Session, month: date, group: str) -> list[_Row]:
    def by(grouping: str) -> Sequence[MarketGroup]:
        return db.scalars(select(MarketGroup).filter_by(month=month, grouping=grouping)).all()

    if group != "product":
        columns = _COLUMNS[group]
        other = [_OTHER, *[""] * (len(columns) - 1)]
        named = [([str(getattr(row, c)) for c in columns], _group(row)) for row in by(group)]
        return listed(named, other)
    rows = by("product")
    products = _products(db, [row.product_id for row in rows])
    known: dict[str, list[_Row]] = defaultdict(list)
    unknown: dict[str, Group] = {}
    for row in rows:
        category = str(row.category)
        if row.product_id:
            product = products[row.product_id]
            known[category].append(([category, product.name_ar, product.name_en], _group(row)))
        else:
            unknown[category] = _group(row)
    categories = [([str(row.category)], _group(row)) for row in by("category")]
    return inside_categories(categories, known, unknown)


def _group(row: MarketGroup) -> Group:
    return Group(**{f.name: getattr(row, f.name) for f in fields(Group)})


def listed(rows: Iterable[_Row], other: list[str], always: Group | None = None) -> list[_Row]:
    shown, rest = hide_small(rows, always)
    shown.sort(key=lambda row: row[0])
    return shown if rest is None else [*shown, (other, rest)]


def inside_categories(
    categories: Iterable[_Row], products: dict[str, list[_Row]], unknown: dict[str, Group]
) -> list[_Row]:
    """The products of every category that the export by category shows, hidden inside it.

    A category that is part of ``other`` there is part of ``other`` here as well: with its
    products one could subtract it, and see the small category it was put in to hide.
    ``unknown`` are the offers whose title nobody has linked yet, always part of the rest.
    """
    rows: list[_Row] = []
    for names, figures in listed(categories, [_OTHER]):
        category = names[0]
        if category == _OTHER:
            rows.append(([_OTHER, "", ""], figures))
        else:
            other = [category, _OTHER, ""]
            rows += listed(products.get(category, []), other, unknown.get(category))
    return rows
