"""The list of offers near somebody (docs/CONTRACT.md section 6, ``GET /listings``).

"Nearest" walks the spatial index outwards from the person and stops when the page is
full, so its cost depends on the page size and not on how many offers exist. Pages
continue by distance alone; app.geo.search_point makes sure that no two offers are
equally far away.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from functools import cached_property, lru_cache
from typing import Any, Protocol

from sqlalchemy import (
    ColumnElement,
    Double,
    Select,
    String,
    bindparam,
    false,
    func,
    literal,
    select,
    tuple_,
    union_all,
)
from sqlalchemy.orm import Session

from app.core import clock
from app.core.arabic import search_query
from app.core.errors import invalid
from app.core.pages import decode_cursor, encode_cursor, page
from app.geo import DEFAULT_GOVERNORATE, GOVERNORATES, governorate_at
from app.models import Listing, User
from app.services import blocks, cards

# How many neighbours to look at before giving up on a rare filter. The second number is
# only reached when the first look did not fill the page.
_LOOKS = (5_000, 50_000)
_SUMMARY_ROWS = 100
_DISCOUNT_POOL = 1_000
_CLOSING_SOON = timedelta(hours=2)
_SAME = ("offer_type", "category", "provider_kind", "provider_id", "governorate")


@dataclass(frozen=True)
class Filters:
    q: str | None = None
    offer_type: str | None = None
    category: str | None = None
    provider_kind: str | None = None
    provider_id: uuid.UUID | None = None
    governorate: str | None = None
    max_price: Decimal | None = None
    verified: bool = False
    hidden: list[uuid.UUID] = field(default_factory=list)

    @cached_property
    def values(self) -> dict[str, Any]:
        """What was asked for, and nothing else."""
        found = {name: getattr(self, name) for name in (*_SAME, "max_price")}
        found = {name: value for name, value in found.items() if value is not None}
        found["now"] = clock.utcnow()
        if self.verified:
            found["verified"] = True
        if self.hidden:
            found["hidden"] = self.hidden
        if self.q is not None:
            found["words"] = search_query(self.q)
        return found

    @cached_property
    def shape(self) -> frozenset[str]:
        """Which filters there are, without their values: one statement serves them all."""
        free = {"free"} if self.offer_type == "free" else set()
        nothing = {"no words"} if self.values.get("words", "") is None else set()
        return frozenset(self.values) | free | nothing

    def conditions(self, row: Any) -> list[ColumnElement[bool]]:
        return _conditions(row, self.shape, self.values.__getitem__)


def _conditions(
    row: Any, shape: frozenset[str], given: Callable[[str], Any]
) -> list[ColumnElement[bool]]:
    """The same filters for the table itself and for a subquery of it. ``given`` returns
    the value of a filter, or a place to fill it in later."""
    found = [row.pickup_end > given("now")]
    found += [getattr(row, name) == given(name) for name in _SAME if name in shape]
    if "max_price" in shape:
        found.append(func.coalesce(row.price, 0) <= given("max_price"))
    if "verified" in shape:
        found.append(row.provider_checked)
    if "hidden" in shape:
        found.append(row.provider_id.not_in(given("hidden")))
    if "no words" in shape:
        found.append(false())
    elif "words" in shape:
        found.append(_holds(row.search, given("words")))
    return found


def matches(search: Any, q: str) -> ColumnElement[bool]:
    """Whether an ``ar_tokens`` value holds every word of ``q``, or a beginning of it."""
    words = search_query(q)
    return false() if words is None else _holds(search, words)


def _holds(search: Any, words: Any) -> ColumnElement[bool]:
    query = func.to_tsquery(literal("simple"), words)
    found: ColumnElement[bool] = search.op("@@", is_comparison=True)(query)
    return found


def _point(viewpoint: cards.Viewpoint) -> str:
    return f"SRID=4326;POINT({viewpoint.lng:.6f} {viewpoint.lat:.6f})"


def _distance() -> ColumnElement[float]:
    """Metres, in the form the spatial index can sort by."""
    point = func.ST_GeogFromText(bindparam("here", type_=String))
    distance: ColumnElement[float] = Listing.geo.op("<->", return_type=Double)(point)
    return distance


def inside(row: Any, west: float, south: float, east: float, north: float) -> Any:
    """Index condition for a rectangle. Slightly generous; callers compare exactly after."""
    ring = (
        f"SRID=4326;POLYGON(({west} {south},{east} {south},{east} {north},{west} {north},"
        f"{west} {south}))"
    )
    return row.geo.op("&&", is_comparison=True)(func.ST_GeogFromText(ring))


# --- Entry --------------------------------------------------------------------
def search(
    db: Session,
    filters: Filters,
    sort: str | None,
    viewpoint: cards.Viewpoint | None,
    limit: int,
    cursor: str | None,
    *,
    held: bool = False,
    everywhere: bool = False,
) -> dict[str, Any]:
    if held:
        # Reserved, and somebody may wait for it: a short list beside the offers themselves.
        result = _by_time(
            db,
            filters,
            "ending_soon",
            viewpoint,
            limit,
            cursor,
            status="reserved",
            everywhere=everywhere,
        )
        return {**result, "items": cards.cards(db, result["items"], viewpoint), "summary": None}
    chosen = sort or ("nearest" if viewpoint else "ending_soon")
    if chosen == "nearest" and viewpoint is None:
        raise invalid("sort", "'nearest' needs lat and lng")
    summary: dict[str, Any] | None = None
    if viewpoint and chosen == "nearest":
        result, summary = _nearest(db, filters, viewpoint, limit, cursor)
    else:
        if viewpoint and chosen == "discount":
            result = _by_discount(db, filters, viewpoint, limit, cursor)
        elif chosen == "discount":
            result = _by_discount_anywhere(db, filters, limit, cursor, everywhere=everywhere)
        else:
            result = _by_time(db, filters, chosen, viewpoint, limit, cursor, everywhere=everywhere)
        if viewpoint and not cursor:
            first, _ = _walk(
                db, filters, _values(viewpoint), _SUMMARY_ROWS, _Closest(1), goes_on=False
            )
            summary = _summary(first)
    result["items"] = cards.cards(db, result["items"], viewpoint)
    result["summary"] = summary
    return result


def by_ids(
    db: Session, viewer: User, ids: list[uuid.UUID], viewpoint: cards.Viewpoint | None
) -> dict[str, Any]:
    """Exactly these offers, in this order, whatever became of them."""
    hidden = blocks.hidden_from(db, viewer)
    rows = db.execute(
        select(*cards.CARD_COLUMNS).where(
            Listing.id.in_(ids),
            Listing.status.not_in(("hidden", "withdrawn")),
            Listing.provider_id.not_in(hidden),
        )
    ).all()
    found = {row.id: row for row in rows}
    shown = [found[i] for i in dict.fromkeys(ids) if i in found]
    return {
        "items": cards.cards(db, shown, viewpoint),
        "has_more": False,
        "next_cursor": None,
        "summary": None,
    }


# --- By distance --------------------------------------------------------------
# These statements are long, and putting one together takes longer than running it. So each
# is made once per shape of a question, with places for the values.
class _Finish(Protocol):
    """Turns the matching offers near somebody (a subquery with the distance ``d``) into the
    rows wanted from them. Each row also says in ``matched`` how many there were."""

    def __call__(self, found: Any) -> Select[Any]: ...
    def __hash__(self) -> int: ...


@dataclass(frozen=True)
class _Closest:
    count: int

    def __call__(self, found: Any) -> Select[Any]:
        within = found.c.d <= bindparam("radius")
        closing = found.c.pickup_end <= bindparam("soon")
        return (
            select(
                found,
                func.count().over().label("matched"),
                func.count().filter(within).over().label("within"),
                func.count().filter(within, closing).over().label("closing"),
            )
            .order_by(found.c.d)
            .limit(self.count)
        )


@dataclass(frozen=True)
class _BestPrice:
    count: int
    goes_on: bool

    def __call__(self, found: Any) -> Select[Any]:
        counted = select(found, func.count().over().label("matched")).subquery("counted")
        rank = -func.coalesce(counted.c.discount_percent, 100)
        query = select(counted, rank.label("rank")).order_by(rank, counted.c.d).limit(self.count)
        if self.goes_on:
            query = query.where(
                tuple_(rank, counted.c.d) > tuple_(bindparam("after_rank"), bindparam("after_d"))
            )
        return query


def _values(viewpoint: cards.Viewpoint) -> dict[str, Any]:
    return {
        "here": _point(viewpoint),
        "radius": (viewpoint.radius_km or 0) * 1000,
        "soon": clock.utcnow() + _CLOSING_SOON,
    }


def _summary(rows: Sequence[Any]) -> dict[str, Any]:
    count, closing = (rows[0].within, rows[0].closing) if rows else (0, 0)
    return {"count": count, "capped": count >= _SUMMARY_ROWS, "closing_soon": closing}


def _nearest(
    db: Session,
    filters: Filters,
    viewpoint: cards.Viewpoint,
    limit: int,
    cursor: str | None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    after = decode_cursor(cursor, float)
    values = _values(viewpoint)
    if after:
        values["after"] = after[0]
    pool = limit + 1 if after else _SUMMARY_ROWS
    rows, horizon = _walk(db, filters, values, pool, _Closest(limit + 1), goes_on=bool(after))
    summary = None if after else _summary(rows)
    shown = rows[:limit]
    # Not full, yet there are neighbours nobody has looked at: let the client go on there.
    go_on = shown[-1].d if len(rows) > limit else horizon
    next_cursor = encode_cursor(go_on) if go_on else None
    return {"items": shown, "has_more": bool(go_on), "next_cursor": next_cursor}, summary


def _walk(
    db: Session,
    filters: Filters,
    values: dict[str, Any],
    pool: int,
    finish: _Finish,
    *,
    goes_on: bool,
) -> tuple[Sequence[Any], float | None]:
    """The wanted rows out of the ``pool`` nearest matching offers, and how far we looked
    if we stopped before the last offer."""
    shape, given = filters.shape, {**values, **filters.values}
    if filters.provider_id:
        # At most a few hundred offers: read them all through their own index.
        return db.execute(_all_by_distance(shape, pool, finish, goes_on), given).all(), None
    rows: Sequence[Any] = []
    for look in _LOOKS:
        wanted, looked = _nearby(shape, look, pool, finish, goes_on)
        rows = db.execute(wanted, given).all()
        if rows and rows[0].matched >= pool:
            return rows, None
        seen, horizon = db.execute(looked, given).one()
        if seen < look:
            return rows, None
        if filters.q is not None:
            # A rare word: the word index knows all its offers.
            return db.execute(_all_by_distance(shape, pool, finish, goes_on), given).all(), None
    return rows, horizon


@lru_cache(maxsize=128)
def _nearby(
    shape: frozenset[str], look: int, pool: int, finish: _Finish, goes_on: bool
) -> tuple[Select[Any], Select[int, Any]]:
    """What is wanted from the ``look`` nearest offers, and how many and how far those are."""
    near = _neighbours(shape, look, goes_on)
    matching = _conditions(near.c, shape, bindparam)
    found = select(near).where(*matching).order_by(near.c.d).limit(pool)
    return finish(found.subquery("found")), select(func.count(), func.max(near.c.d))


def _neighbours(shape: frozenset[str], look: int, goes_on: bool) -> Any:
    distance = _distance()
    # What a card needs, and what the filters outside the index look at.
    columns = [
        *cards.CARD_COLUMNS,
        *([Listing.search] if "words" in shape else []),
        *([Listing.provider_checked] if "verified" in shape else []),
    ]
    query = select(*columns, distance.label("d")).where(Listing.status == "active")
    if goes_on:
        query = query.where(distance > bindparam("after"))
    # What an index can sort by distance is asked for here, so that rare food is not
    # looked for among everything. The other filters follow on what this finds.
    if "category" in shape and "governorate" not in shape:
        query = query.where(Listing.category == bindparam("category"))
    elif "free" in shape:
        query = query.where(Listing.offer_type == literal("free", literal_execute=True))
    if "governorate" in shape:
        query = query.where(Listing.governorate == bindparam("governorate"))
    return query.order_by(distance).limit(look).subquery("near")


@lru_cache(maxsize=128)
def _all_by_distance(
    shape: frozenset[str], pool: int, finish: _Finish, goes_on: bool
) -> Select[Any]:
    every = (
        select(*cards.CARD_COLUMNS, _distance().label("d"))
        .where(Listing.status == "active", *_conditions(Listing, shape, bindparam))
        .cte("every")
        .prefix_with("MATERIALIZED")
    )
    found = select(every).order_by(every.c.d).limit(pool)
    if goes_on:
        found = found.where(every.c.d > bindparam("after"))
    return finish(found.subquery("found"))


def _by_discount(
    db: Session,
    filters: Filters,
    viewpoint: cards.Viewpoint,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    """The best offers among the thousand nearest. Free food counts as 100 %."""
    after: tuple[Any, ...] | None = decode_cursor(cursor, int, float)
    values = _values(viewpoint)
    if after:
        values |= {"after_rank": after[0], "after_d": after[1]}
    finish = _BestPrice(limit + 1, goes_on=bool(after))
    rows, _ = _walk(db, filters, values, _DISCOUNT_POOL, finish, goes_on=False)
    return page(rows, limit, lambda row: encode_cursor(row.rank, row.d))


# --- By time ------------------------------------------------------------------
def _in_order(
    filters: Filters,
    viewpoint: cards.Viewpoint | None,
    count: int,
    *,
    newest: bool = False,
    status: str = "active",
    everywhere: bool = False,
    after: tuple[Any, ...] | None = None,
) -> Select[Any]:
    """The first ``count`` offers: of one governorate, of one shop, or of the whole country."""
    conditions = [
        # Written out, because the indexes of this table are made for one status each.
        Listing.status == literal(status, literal_execute=True),
        *filters.conditions(Listing),
    ]

    def order(row: Any) -> list[Any]:
        return [row.created_at.desc(), row.id.desc()] if newest else [row.pickup_end, row.id]

    if after and newest:
        conditions.append(tuple_(Listing.created_at, Listing.id) < tuple_(*after))
    elif after:
        conditions.append(tuple_(Listing.pickup_end, Listing.id) > tuple_(*after))
    query = select(*cards.CARD_COLUMNS).where(*conditions).order_by(*order(Listing)).limit(count)
    if filters.governorate or filters.provider_id:
        return query
    if not everywhere:
        here = governorate_at(viewpoint.lat, viewpoint.lng) if viewpoint else None
        return query.where(Listing.governorate == (here or DEFAULT_GOVERNORATE))
    # The indexes know the order within one governorate, so the first of each are enough.
    each = [query.where(Listing.governorate == code) for code in GOVERNORATES]
    every = union_all(*each).subquery("every")
    return select(every).order_by(*order(every.c)).limit(count)


def _by_time(
    db: Session,
    filters: Filters,
    sort: str,
    viewpoint: cards.Viewpoint | None,
    limit: int,
    cursor: str | None,
    *,
    status: str = "active",
    everywhere: bool = False,
) -> dict[str, Any]:
    newest = sort == "newest"
    query = _in_order(
        filters,
        viewpoint,
        limit + 1,
        newest=newest,
        status=status,
        everywhere=everywhere,
        after=decode_cursor(cursor, datetime, uuid.UUID),
    )

    def place(row: Any) -> str:
        return encode_cursor(row.created_at if newest else row.pickup_end, row.id)

    return page(list(db.execute(query).all()), limit, place)


def _by_discount_anywhere(
    db: Session, filters: Filters, limit: int, cursor: str | None, *, everywhere: bool
) -> dict[str, Any]:
    """Without a position: the best offers among the thousand that close first."""
    pool = _in_order(filters, None, _DISCOUNT_POOL, everywhere=everywhere).subquery("pool")
    rank = -func.coalesce(pool.c.discount_percent, 100)
    order = (rank, pool.c.pickup_end, pool.c.id)
    query = select(pool, rank.label("rank")).order_by(*order).limit(limit + 1)
    after = decode_cursor(cursor, int, datetime, uuid.UUID)
    if after:
        query = query.where(tuple_(*order) > tuple_(*after))
    rows = list(db.execute(query).all())
    return page(rows, limit, lambda row: encode_cursor(row.rank, row.pickup_end, row.id))
