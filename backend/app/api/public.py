"""Section 18.2: what a visitor sees. The same for everybody, so that a CDN may keep it."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from app.api.deps import Db
from app.reference import CategorySlug, GovernorateCode, OfferType
from app.schemas.catalog import Teaser, TeaserMap, Teasers
from app.services import teasers

router = APIRouter(prefix="/public", tags=["public"])

_CACHE = "public, max-age=60, stale-while-revalidate=300"


@router.get("/offers", response_model=Teasers)
def get_offers(
    db: Db,
    response: Response,
    governorate: GovernorateCode | None = None,
    category: CategorySlug | None = None,
    offer_type: OfferType | None = None,
    limit: Annotated[int, Query(ge=1, le=teasers.MOST)] = 12,
) -> Any:
    response.headers["Cache-Control"] = _CACHE
    return teasers.offers(db, governorate, category, offer_type, limit)


@router.get("/offers/{listing_id}", response_model=Teaser)
def get_offer(listing_id: uuid.UUID, db: Db, response: Response) -> Any:
    found = teasers.offer(db, listing_id)
    response.headers["Cache-Control"] = _CACHE
    return found


@router.get("/map", response_model=TeaserMap)
def get_public_map(db: Db, response: Response) -> Any:
    response.headers["Cache-Control"] = _CACHE
    return teasers.by_governorate(db)
