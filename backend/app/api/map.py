"""Section 6: ``GET /map``."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from app.api.deps import Caller, Db
from app.core.errors import invalid
from app.reference import CategorySlug, OfferType
from app.schemas.catalog import MapResponse
from app.services import map as offers_map
from app.services.feed import Filters

router = APIRouter(prefix="/map", tags=["listings"])


def box_of(bbox: str) -> offers_map.Box:
    try:
        west, south, east, north = (float(part) for part in bbox.split(","))
    except ValueError:
        raise invalid("bbox", "four numbers: west,south,east,north") from None
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise invalid("bbox", "west < east and south < north, in degrees")
    return offers_map.Box(west, south, east, north)


@router.get("", response_model=MapResponse)
def get_map(
    viewer: Caller,
    db: Db,
    response: Response,
    bbox: Annotated[str, Query(max_length=200)],
    zoom: Annotated[float, Query(ge=0, le=20)],
    offer_type: OfferType | None = None,
    category: CategorySlug | None = None,
    q: Annotated[str | None, Query(min_length=2, max_length=80)] = None,
    verified: bool = False,
) -> Any:
    response.headers["Cache-Control"] = "private, max-age=30"
    filters = Filters(q=q, offer_type=offer_type, category=category, verified=verified)
    return offers_map.view(db, viewer, box_of(bbox), int(zoom), filters)
