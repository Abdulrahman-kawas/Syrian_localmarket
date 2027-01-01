"""Section 6: offers."""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends, Query, status

from app.api.deps import Caller, Db, IdempotencyKey
from app.core.errors import invalid
from app.core.pages import Cursor, Limit, Page
from app.core.rate_limit import spend
from app.core.types import MoneyIn
from app.geo import governorate_at
from app.reference import CategorySlug, GovernorateCode, OfferType, ProviderKind
from app.schemas.catalog import (
    Feed,
    InLineList,
    Line,
    ListingInput,
    ListingOut,
    ListingPatch,
    ListingReportIn,
    OwnerCard,
    StockIn,
    WaitingList,
)
from app.schemas.common import Created, Latitude, Longitude
from app.services import feed, listings, searches, waits
from app.services.blocks import hidden_from
from app.services.cards import Viewpoint

router = APIRouter(prefix="/listings", tags=["listings"])


async def viewpoint(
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


async def _ids(ids: Annotated[str | None, Query(max_length=2000)] = None) -> list[uuid.UUID] | None:
    if ids is None:
        return None
    try:
        parsed = [uuid.UUID(part.strip()) for part in ids.split(",") if part.strip()]
    except ValueError:
        raise invalid("ids", "a comma separated list of ids") from None
    if len(parsed) > 50:
        raise invalid("ids", "at most 50")
    return parsed


@router.get("", response_model=Feed)
def get_listings(
    viewer: Caller,
    db: Db,
    here: Annotated[Viewpoint | None, Depends(viewpoint)],
    ids: Annotated[list[uuid.UUID] | None, Depends(_ids)],
    radius_km: Annotated[float, Query(ge=0.5, le=100)] = 10,
    governorate: GovernorateCode | None = None,
    q: Annotated[str | None, Query(min_length=2, max_length=80)] = None,
    offer_type: OfferType | None = None,
    category: CategorySlug | None = None,
    provider_kind: ProviderKind | None = None,
    provider_id: uuid.UUID | None = None,
    max_price: Annotated[MoneyIn | None, Query()] = None,
    verified: bool = False,
    sort: Literal["nearest", "ending_soon", "newest", "discount"] | None = None,
    held: bool = False,
    everywhere: bool = False,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    if here:
        here = replace(here, radius_km=radius_km)
    if ids is not None:
        return feed.by_ids(db, viewer, ids, here)
    filters = feed.Filters(
        q=q,
        offer_type=offer_type,
        category=category,
        provider_kind=provider_kind,
        provider_id=provider_id,
        governorate=governorate,
        max_price=max_price,
        verified=verified,
        hidden=hidden_from(db, viewer),
    )
    result = feed.search(db, filters, sort, here, limit, cursor, held=held, everywhere=everywhere)
    if q and not cursor and not held:
        near = result["summary"]
        place = governorate or (governorate_at(here.lat, here.lng) if here else None)
        searches.note(q, place, found=bool(near["count"] if near else result["items"]))
    return result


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


@router.get("/waiting", response_model=WaitingList)
def get_waiting(user: Caller, db: Db) -> Any:
    return waits.mine(db, user)


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(
    listing_id: uuid.UUID,
    viewer: Caller,
    db: Db,
    here: Annotated[Viewpoint | None, Depends(viewpoint)],
) -> Any:
    listing = listings.visible(db, listing_id, viewer)
    return listings.detail(db, listing, viewer, here)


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


@router.post("/{listing_id}/wait", status_code=status.HTTP_201_CREATED, response_model=Line)
def join_line(listing_id: uuid.UUID, user: Caller, db: Db) -> Any:
    spend("claim", user.id)
    return {**waits.join(db, listing_id, user), "can_join": False}


@router.delete("/{listing_id}/wait", status_code=status.HTTP_204_NO_CONTENT)
def leave_line(listing_id: uuid.UUID, user: Caller, db: Db) -> None:
    waits.leave(db, listing_id, user)


@router.get("/{listing_id}/waits", response_model=InLineList)
def get_line(listing_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return waits.people(db, listing_id, user)


@router.post("/{listing_id}/report", status_code=status.HTTP_201_CREATED, response_model=Created)
def report_listing(listing_id: uuid.UUID, data: ListingReportIn, user: Caller, db: Db) -> Any:
    return listings.report(db, listing_id, user, data.kind, data.note)
