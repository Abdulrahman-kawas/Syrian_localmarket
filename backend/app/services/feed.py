"""The list of offers near somebody (docs/CONTRACT.md section 6, ``GET /listings``).

"Nearest" walks the spatial index outwards from the person and stops when the page is
full, so its cost depends on the page size and not on how many offers exist. Pages
continue by distance alone; app.geo.search_point makes sure that no two offers are
equally far away.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Double, false, func, literal, select, tuple_
from sqlalchemy.orm import Session

from app.core import clock
from app.core.arabic import search_query
from app.core.errors import invalid
from app.core.pages import decode_cursor, encode_cursor, page
from app.geo import DEFAULT_GOVERNORATE, governorate_at
from app.models import Listing, User
from app.services import blocks, cards

# How many neighbours to look at before giving up on a rare filter. The second number is
# only reached when the first look did not fill the page.
_LOOKS = (5_000, 50_000)
_SUMMARY_ROWS = 100
_DISCOUNT_POOL = 1_000
_CLOSING_SOON = timedelta(hours=2)


@dataclass(frozen=True)
class Filters:
    q: str | None = None
    offer_type: str | None = None
    category: str | None = None
    provider_kind: str | None = None
    provider_id: uuid.UUID | None = None
    governorate: str | None = None
    max_price: Decimal | None = None
    hidden: list[uuid.UUID] = field(default_factory=list)

    def conditions(self, row: Any) -> list[ColumnElement[bool]]:
        """The same filters for the table itself and for a subquery of it."""
        found = [row.pickup_end > clock.utcnow()]
        for name in ("offer_type", "category", "provider_kind", "provider_id", "governorate"):
            value = getattr(self, name)
            if value is not None:
                found.append(getattr(row, name) == value)
        if self.max_price is not None:
            found.append(func.coalesce(row.price, 0) <= self.max_price)
        if self.hidden:
            found.append(row.provider_id.not_in(self.hidden))
        if self.q is not None:
            found.append(matches(row.search, self.q))
        return found


def matches(search: Any, q: str) -> ColumnElement[bool]:
    """Whether an ``ar_tokens`` value holds every word of ``q``, or a beginning of it."""
    words = search_query(q)
    if words is None:
        return false()
    found: ColumnElement[bool] = search.op("@@", is_comparison=True)(
        func.to_tsquery(literal("simple"), words)
    )
    return found


def distance_from(row: Any, viewpoint: cards.Viewpoint) -> ColumnElement[float]:
    """Metres, in the form the spatial index can sort by."""
    point = func.ST_GeogFromText(f"SRID=4326;POINT({viewpoint.lng:.6f} {viewpoint.lat:.6f})")
    distance: ColumnElement[float] = row.geo.op("<->", return_type=Double)(point)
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
) -> dict[str, Any]:
    chosen = sort or ("nearest" if viewpoint else "ending_soon")
    if chosen in ("nearest", "discount") and viewpoint is None:
        raise invalid("sort", f"'{chosen}' needs lat and lng")
    summary: dict[str, Any] | None = None
    result: dict[str, Any]
    if chosen == "nearest":
        assert viewpoint
        rows, more, next_cursor, summary = _nearest(db, filters, viewpoint, limit, cursor)
        result = {"items": rows, "has_more": more, "next_cursor": next_cursor}
    else:
        if chosen == "discount":
            assert viewpoint
            result = _by_discount(db, filters, viewpoint, limit, cursor)
        else:
            result = _by_time(db, filters, chosen, viewpoint, limit, cursor)
        if viewpoint and not cursor:
            near, _ = _walk(db, filters, viewpoint, None, _SUMMARY_ROWS)
            summary = _summary(near, viewpoint)
    result["items"] = cards.cards(db, result["items"], viewpoint)
    result["summary"] = summary
    return result


def by_ids(
    db: Session, viewer: User | None, ids: list[uuid.UUID], viewpoint: cards.Viewpoint | None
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
def _nearest(
    db: Session,
    filters: Filters,
    viewpoint: cards.Viewpoint,
    limit: int,
    cursor: str | None,
) -> tuple[list[Any], bool, str | None, dict[str, Any] | None]:
    after = decode_cursor(cursor, float)
    wanted = limit + 1 if after else max(limit + 1, _SUMMARY_ROWS)
    rows, horizon = _walk(db, filters, viewpoint, after[0] if after else None, wanted)
    summary = None if after else _summary(rows, viewpoint)
    shown = rows[:limit]
    if len(rows) > limit:
        return shown, True, encode_cursor(shown[-1].d), summary
    # Not full, yet there are neighbours nobody has looked at: let the client go on.
    return shown, horizon is not None, encode_cursor(horizon) if horizon else None, summary


def _walk(
    db: Session,
    filters: Filters,
    viewpoint: cards.Viewpoint,
    after: float | None,
    wanted: int,
) -> tuple[list[Any], float | None]:
    """Up to ``wanted`` matching offers by distance, and how far we looked if we stopped
    before the last offer."""
    if filters.provider_id:
        # At most a few hundred offers: read them all through their own index.
        return _all_by_distance(db, filters, viewpoint, after, wanted), None
    rows: list[Any] = []
    for look in _LOOKS:
        near = _neighbours(filters, viewpoint, after, look)
        rows = list(
            db.execute(
                select(near).where(*filters.conditions(near.c)).order_by(near.c.d).limit(wanted)
            ).all()
        )
        if len(rows) >= wanted:
            return rows, None
        seen, horizon = db.execute(select(func.count(), func.max(near.c.d))).one()
        if seen < look:
            return rows, None
        if filters.q is not None:
            # A rare word: the word index knows all its offers.
            return _all_by_distance(db, filters, viewpoint, after, wanted), None
    return rows, horizon


def _columns(filters: Filters) -> list[Any]:
    return [*cards.CARD_COLUMNS, *([Listing.search] if filters.q is not None else [])]


def _neighbours(
    filters: Filters, viewpoint: cards.Viewpoint, after: float | None, look: int
) -> Any:
    distance = distance_from(Listing, viewpoint)
    query = select(*_columns(filters), distance.label("d")).where(Listing.status == "active")
    if after is not None:
        query = query.where(distance > after)
    if filters.offer_type == "free":
        query = query.where(Listing.offer_type == literal("free", literal_execute=True))
    if filters.governorate:
        query = query.where(Listing.governorate == filters.governorate)
    return query.order_by(distance).limit(look).subquery("near")


def _all_by_distance(
    db: Session,
    filters: Filters,
    viewpoint: cards.Viewpoint,
    after: float | None,
    wanted: int,
) -> list[Any]:
    found = (
        select(*cards.CARD_COLUMNS, distance_from(Listing, viewpoint).label("d"))
        .where(Listing.status == "active", *filters.conditions(Listing))
        .cte("found")
        .prefix_with("MATERIALIZED")
    )
    query = select(found).order_by(found.c.d).limit(wanted)
    if after is not None:
        query = query.where(found.c.d > after)
    return list(db.execute(query).all())


def _summary(rows: list[Any], viewpoint: cards.Viewpoint) -> dict[str, Any]:
    metres = (viewpoint.radius_km or 0) * 1000
    near = [row for row in rows[:_SUMMARY_ROWS] if row.d <= metres]
    soon = clock.utcnow() + _CLOSING_SOON
    return {
        "count": len(near),
        "capped": len(near) >= _SUMMARY_ROWS,
        "closing_soon": sum(row.pickup_end <= soon for row in near),
    }


def _by_discount(
    db: Session,
    filters: Filters,
    viewpoint: cards.Viewpoint,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    """The best offers among the thousand nearest. Free food counts as 100 %."""
    rows, _ = _walk(db, filters, viewpoint, None, _DISCOUNT_POOL)

    def rank(row: Any) -> tuple[int, float]:
        return -(100 if row.discount_percent is None else row.discount_percent), row.d

    after = decode_cursor(cursor, int, float)
    ranked = sorted((row for row in rows if after is None or rank(row) > after), key=rank)
    return page(ranked[: limit + 1], limit, lambda row: encode_cursor(*rank(row)))


# --- By time ------------------------------------------------------------------
def _by_time(
    db: Session,
    filters: Filters,
    sort: str,
    viewpoint: cards.Viewpoint | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    conditions = [Listing.status == "active", *filters.conditions(Listing)]
    if filters.governorate is None and filters.provider_id is None:
        here = governorate_at(viewpoint.lat, viewpoint.lng) if viewpoint else None
        conditions.append(Listing.governorate == (here or DEFAULT_GOVERNORATE))
    after = decode_cursor(cursor, datetime, uuid.UUID)
    query = select(*cards.CARD_COLUMNS)
    if sort == "newest":
        key = tuple_(Listing.created_at, Listing.id)
        if after:
            conditions.append(key < tuple_(*after))
        query = query.order_by(Listing.created_at.desc(), Listing.id.desc())
    else:
        key = tuple_(Listing.pickup_end, Listing.id)
        if after:
            conditions.append(key > tuple_(*after))
        query = query.order_by(Listing.pickup_end, Listing.id)
    rows = db.execute(query.where(*conditions).limit(limit + 1)).all()

    def place(row: Any) -> str:
        return encode_cursor(row.created_at if sort == "newest" else row.pickup_end, row.id)

    return page(list(rows), limit, place)
