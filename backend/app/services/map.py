"""What the map shows (docs/CONTRACT.md section 6, ``GET /map``).

Close up: one pin per business and one per 500 m household cell. Further out: counts on
the tile grid. Counts are kept in memory for half a minute per tile, because everybody
who opens the map of a city asks for the same few tiles.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import case, func, literal_column, select
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.orm import Session

from app.geo import TILE_ZOOM, home_cell, tile_corner, tile_of
from app.models import Listing, User
from app.reference import INDIVIDUAL
from app.services import blocks
from app.services.feed import Filters, inside

MAX_PLACES = 300
# With more offers than this in view there is no point in counting places first.
_MAX_ROWS = 5_000
_IDS_PER_PLACE = 20
# A tile is 512 px wide on screen and is split into 4 x 4 cells.
_CELL_SHIFT = 2
_MAX_TILES = 48
_INDEX_FROM_ZOOM = 9
_KEEP_SECONDS = 30
_KEEP_TILES = 4_096
_BBOX_PADDING = 0.0005


@dataclass(frozen=True)
class Box:
    west: float
    south: float
    east: float
    north: float

    def holds(self, lat: float, lng: float) -> bool:
        return self.south <= lat <= self.north and self.west <= lng <= self.east


@dataclass(frozen=True)
class Tile:
    zoom: int
    x: int
    y: int


# --- Entry --------------------------------------------------------------------
def view(db: Session, viewer: User | None, box: Box, zoom: int, filters: Filters) -> dict[str, Any]:
    tiles = _tiles(box, zoom)
    clusters = _clusters(db, tiles, filters)
    if sum(cluster["count"] for cluster in clusters) <= _MAX_ROWS:
        hidden = blocks.hidden_from(db, viewer)
        places = _places(db, box, filters, hidden)
        if len(places) <= MAX_PLACES:
            return {"mode": "places", "places": places, "clusters": []}
    seen = [c for c in clusters if box.holds(c["lat"], c["lng"])]
    return {"mode": "clusters", "places": [], "clusters": seen}


# --- Pins ---------------------------------------------------------------------
def _places(
    db: Session, box: Box, filters: Filters, hidden: list[uuid.UUID]
) -> list[dict[str, Any]]:
    home = Listing.provider_kind == INDIVIDUAL
    soonest: Any = aggregate_order_by(literal_column("listings.id"), Listing.pickup_end, Listing.id)
    is_free = Listing.offer_type == "free"
    # A business is one place; so are all homes of a cell, which share a public point.
    owner = case((home, None), else_=Listing.provider_id)
    rows = db.execute(
        select(
            owner.label("owner"),
            func.min(Listing.provider_kind).label("kind"),
            func.min(Listing.provider_name).label("name"),
            Listing.public_lat,
            Listing.public_lng,
            func.count().label("listing_count"),
            func.count().filter(is_free).label("free_count"),
            func.min(Listing.price).label("from_price"),
            func.array_agg(soonest).label("ids"),
        )
        .where(*_in_view(box), *filters.conditions(Listing), Listing.provider_id.not_in(hidden))
        .group_by("owner", Listing.public_lat, Listing.public_lng)
        .limit(MAX_PLACES + 1)
    ).all()
    return [_place(row) for row in rows]


def _place(row: Any) -> dict[str, Any]:
    home = row.owner is None
    cell = home_cell(row.public_lat, row.public_lng)
    return {
        "key": f"home:{cell[0]}:{cell[1]}" if home else str(row.owner),
        "kind": "home_area" if home else "provider",
        "lat": row.public_lat,
        "lng": row.public_lng,
        "exact": not home,
        "name": row.name,
        "provider_kind": row.kind,
        "listing_count": row.listing_count,
        "free_count": row.free_count,
        "from_price": row.from_price,
        "listing_ids": row.ids[:_IDS_PER_PLACE],
    }


def _in_view(box: Box) -> list[Any]:
    return [
        Listing.status == "active",
        inside(Listing, box.west, box.south, box.east, box.north),
        Listing.public_lat.between(box.south, box.north),
        Listing.public_lng.between(box.west, box.east),
    ]


# --- Clusters -----------------------------------------------------------------
class _TileCache:
    """Clusters per tile and filter, for half a minute, for a bounded number of tiles."""

    def __init__(self) -> None:
        self._kept: OrderedDict[Any, tuple[float, list[dict[str, Any]]]] = OrderedDict()
        self._lock = threading.Lock()
        # Many phones ask for an expired tile at once; one of them asks the database.
        self.loading = [threading.Lock() for _ in range(32)]

    def get(self, key: Any) -> list[dict[str, Any]] | None:
        with self._lock:
            kept = self._kept.get(key)
            return kept[1] if kept and kept[0] > time.monotonic() else None

    def put(self, key: Any, clusters: list[dict[str, Any]]) -> None:
        with self._lock:
            self._kept[key] = (time.monotonic() + _KEEP_SECONDS, clusters)
            self._kept.move_to_end(key)
            while len(self._kept) > _KEEP_TILES:
                self._kept.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._kept.clear()


cache = _TileCache()


def _tiles(box: Box, zoom: int) -> list[Tile]:
    """The tiles under the view; coarser ones when the zoom does not fit the box."""
    left, top = tile_of(box.north, box.west)
    right, bottom = tile_of(box.south, box.east)
    while True:
        shift = TILE_ZOOM - zoom
        columns = range(left >> shift, (right >> shift) + 1)
        rows = range(top >> shift, (bottom >> shift) + 1)
        if len(columns) * len(rows) <= _MAX_TILES or zoom == 0:
            return [Tile(zoom, x, y) for y in rows for x in columns]
        zoom -= 1


def _clusters(db: Session, tiles: list[Tile], filters: Filters) -> list[dict[str, Any]]:
    if filters.q is not None:  # rarely the same twice, and never many rows
        return [c for part in _count(db, tiles, filters).values() for c in part]
    wanted = (filters.offer_type, filters.category)
    found = {tile: cache.get((tile, wanted)) for tile in tiles}
    if any(part is None for part in found.values()):
        with cache.loading[hash((tiles[0].zoom, wanted)) % len(cache.loading)]:
            missing = []
            for tile in tiles:
                found[tile] = cache.get((tile, wanted))
                if found[tile] is None:
                    missing.append(tile)
            if missing:
                for tile, part in _count(db, missing, filters).items():
                    cache.put((tile, wanted), part)
                    found[tile] = part
    return [cluster for part in found.values() for cluster in part or ()]


def _count(
    db: Session, tiles: Iterable[Tile], filters: Filters
) -> dict[Tile, list[dict[str, Any]]]:
    """Group the offers under these tiles by cell."""
    result: dict[Tile, list[dict[str, Any]]] = {tile: [] for tile in tiles}
    zoom = next(iter(result)).zoom
    shift = TILE_ZOOM - zoom
    left, right = min(t.x for t in result), max(t.x for t in result)
    top, bottom = min(t.y for t in result), max(t.y for t in result)
    north, west = tile_corner(left, top, zoom)
    south, east = tile_corner(right + 1, bottom + 1, zoom)
    cell = max(shift - _CELL_SHIFT, 0)
    cell_x = Listing.tile_x.op(">>")(literal_column(str(cell)))
    cell_y = Listing.tile_y.op(">>")(literal_column(str(cell)))
    rows = db.execute(
        select(
            cell_x.label("x"),
            cell_y.label("y"),
            func.count().label("count"),
            func.count().filter(Listing.offer_type == "free").label("free_count"),
            func.avg(Listing.public_lat).label("lat"),
            func.avg(Listing.public_lng).label("lng"),
            func.min(Listing.public_lng).label("west"),
            func.min(Listing.public_lat).label("south"),
            func.max(Listing.public_lng).label("east"),
            func.max(Listing.public_lat).label("north"),
        )
        .where(
            Listing.status == "active",
            # Far out, reading the table beats the index; close up it is the other way.
            *([inside(Listing, west, south, east, north)] if zoom >= _INDEX_FROM_ZOOM else []),
            Listing.tile_x.between(left << shift, ((right + 1) << shift) - 1),
            Listing.tile_y.between(top << shift, ((bottom + 1) << shift) - 1),
            *filters.conditions(Listing),
        )
        .group_by("x", "y")
    ).all()
    back = shift - cell
    for row in rows:
        tile = Tile(zoom, row.x >> back, row.y >> back)
        if tile in result:
            result[tile].append(_cluster(row))
    return result


def _cluster(row: Any) -> dict[str, Any]:
    pad = _BBOX_PADDING
    return {
        "lat": round(row.lat, 6),
        "lng": round(row.lng, 6),
        "count": row.count,
        "free_count": row.free_count,
        "bbox": tuple(
            round(value, 6)
            for value in (row.west - pad, row.south - pad, row.east + pad, row.north + pad)
        ),
    }
