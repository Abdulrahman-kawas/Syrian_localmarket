"""Section 19: shops on the map, and what lies under a pin."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, Response

from app.api.deps import Db, MaybeCaller
from app.api.map import box_of
from app.core.errors import invalid
from app.core.rate_limit import shops_limit
from app.reference import GovernorateCode
from app.schemas.catalog import BusinessKind
from app.schemas.common import Latitude, Longitude
from app.schemas.geo import GeoAddress, GeoHit, ShopPins, StreetShops
from app.services import shops, streets

router = APIRouter(tags=["map"])

Search = Annotated[str, Query(min_length=2, max_length=80)]


@router.get("/shops", response_model=ShopPins)
def get_shops(
    request: Request,
    viewer: MaybeCaller,
    db: Db,
    response: Response,
    bbox: Annotated[str, Query(max_length=200)],
    q: Search | None = None,
    kind: BusinessKind | None = None,
) -> Any:
    shops_limit(request, viewer.id if viewer else None)
    response.headers["Cache-Control"] = "private, max-age=30"
    return shops.on_map(db, viewer, box_of(bbox), q, kind)


@router.get("/shops/on-street", response_model=StreetShops)
def get_shops_on_street(
    request: Request, viewer: MaybeCaller, db: Db, street: Search, lat: Latitude, lng: Longitude
) -> Any:
    shops_limit(request, viewer.id if viewer else None)
    return shops.on_street(db, viewer, street, lat, lng)


@router.get("/geo/address", response_model=GeoAddress)
def get_address(db: Db, lat: Latitude, lng: Longitude) -> Any:
    return streets.address(db, lat, lng)


@router.get("/geo/search", response_model=list[GeoHit])
def get_search(
    db: Db,
    q: Search,
    governorate: GovernorateCode | None = None,
    lat: Latitude | None = None,
    lng: Longitude | None = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
) -> Any:
    if (lat is None) != (lng is None):
        raise invalid("lng" if lat is not None else "lat", "send both or neither")
    at = (lat, lng) if lat is not None and lng is not None else None
    return streets.search(db, q, governorate, at, limit)
