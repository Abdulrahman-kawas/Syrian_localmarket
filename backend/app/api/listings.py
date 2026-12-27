"""Section 6: offers."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Query, status

from app.api.deps import Caller, Db, IdempotencyKey, Viewer
from app.core.errors import invalid
from app.core.pages import Cursor, Limit, Page
from app.core.rate_limit import spend
from app.schemas.catalog import (
    ListingInput,
    ListingOut,
    ListingPatch,
    ListingReportIn,
    OwnerCard,
    StockIn,
)
from app.schemas.common import Created, Latitude, Longitude
from app.services import listings
from app.services.cards import Viewpoint

router = APIRouter(prefix="/listings", tags=["listings"])


def viewpoint(
    lat: Annotated[Latitude | None, Query()] = None,
    lng: Annotated[Longitude | None, Query()] = None,
) -> Viewpoint | None:
    if (lat is None) != (lng is None):
        raise invalid("lng" if lng is None else "lat", "send both or neither")
    return Viewpoint(lat, lng) if lat is not None and lng is not None else None


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ListingOut)
def post_listing(data: ListingInput, user: Caller, key: IdempotencyKey, db: Db) -> Any:
    spend("listing", user.id)
    return listings.create(db, user, data, key)


@router.get("/mine", response_model=Page[OwnerCard])
def get_mine(
    user: Caller,
    db: Db,
    state: Literal["live", "past"] = "live",
    provider_id: uuid.UUID | None = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return listings.mine(db, user, state, provider_id, limit, cursor)


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(
    listing_id: uuid.UUID,
    viewer: Viewer,
    db: Db,
    lat: Annotated[Latitude | None, Query()] = None,
    lng: Annotated[Longitude | None, Query()] = None,
) -> Any:
    listing = listings.visible(db, listing_id, viewer)
    return listings.detail(db, listing, viewer, viewpoint(lat, lng))


@router.patch("/{listing_id}", response_model=ListingOut)
def patch_listing(
    listing_id: uuid.UUID, patch: Annotated[ListingPatch, Body()], user: Caller, db: Db
) -> Any:
    return listings.edit(db, listing_id, user, patch)


@router.put("/{listing_id}/stock", response_model=ListingOut)
def put_stock(listing_id: uuid.UUID, data: StockIn, user: Caller, db: Db) -> Any:
    return listings.set_stock(db, listing_id, user, data.quantity_available)


@router.delete("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_listing(
    listing_id: uuid.UUID, user: Caller, db: Db, cancel_claims: bool = False
) -> None:
    listings.withdraw(db, listing_id, user, cancel_claims=cancel_claims)


@router.post("/{listing_id}/report", status_code=status.HTTP_201_CREATED, response_model=Created)
def report_listing(listing_id: uuid.UUID, data: ListingReportIn, user: Caller, db: Db) -> Any:
    return listings.report(db, listing_id, user, data.kind, data.note)
