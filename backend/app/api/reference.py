"""Section 4: what the apps need to know before anybody signs in."""

from __future__ import annotations

import threading
import time
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response
from sqlalchemy import func, select

from app.api.deps import Db
from app.core import clock, proof
from app.core.config import settings
from app.geo import DEFAULT_GOVERNORATE, GOVERNORATES, coverage, outlines
from app.geo.places import find_places
from app.models import Listing
from app.reference import CATEGORIES, GovernorateCode
from app.schemas.catalog import CategoryOut, CoverageOut, GovernorateOut, PlaceOut
from app.schemas.common import Latitude, Longitude
from app.schemas.config import ConfigOut
from app.services import claims, lifecycle, listings, sign_in

router = APIRouter(tags=["reference"])

_OSM = "© OpenStreetMap contributors"
_MAPS = {
    "openfreemap": (
        "https://tiles.openfreemap.org/planet/latest",
        "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
        f"OpenFreeMap © OpenMapTiles {_OSM}",
    ),
    "maptiler": (
        "https://api.maptiler.com/tiles/v3/tiles.json?key=",
        "https://api.maptiler.com/fonts/{fontstack}/{range}.pbf?key=",
        f"© MapTiler {_OSM}",
    ),
}


def _map() -> dict[str, Any]:
    provider = settings.map_provider
    tilejson: str | None = settings.map_tilejson_url or None
    glyphs: str | None = settings.map_glyphs_url or None
    attribution = _OSM
    if provider in _MAPS:
        tilejson, glyphs, attribution = _MAPS[provider]
        if provider == "maptiler":
            tilejson += settings.maptiler_api_key
            glyphs += settings.maptiler_api_key
    elif provider == "none":
        tilejson = glyphs = None
        attribution = ""
    return {
        "provider": provider,
        "tilejson_url": tilejson,
        "glyphs_url": glyphs,
        "attribution": attribution,
    }


@router.get("/config", response_model=ConfigOut)
def get_config(response: Response) -> Any:
    response.headers["Cache-Control"] = "max-age=300"
    return {
        "app": {
            "name_ar": settings.app_name_ar,
            "name_en": settings.app_name_en,
            "min_version": settings.min_app_version,
        },
        "server_time": clock.utcnow(),
        "features": {
            "push": settings.push_provider != "none",
            "whatsapp": settings.whatsapp_provider != "none",
            "email": settings.email_provider != "none",
            "ai": settings.ai_provider != "none",
            "delivery": True,
            "shipping": settings.shipping,
        },
        "sign_in": {
            "google_client_id": next(iter(settings.google_client_ids), None),
            "email": sign_in.email_is_on(),
            "password": settings.password_sign_in == "all",
        },
        "map": _map(),
        "qr_public_keys": [
            {"kid": settings.qr_signing_kid, "key": proof.b64url(proof.public_key())}
        ],
        "supported_countries": settings.supported_countries,
        "default_governorate": DEFAULT_GOVERNORATE,
        "currency": {"code": "SYP", "label_ar": "ل.س", "label_en": "SYP"},
        "limits": {
            "min_discount_percent": listings.MIN_DISCOUNT_PERCENT,
            "free_hold_minutes_default": lifecycle.FREE_HOLD_MINUTES,
            "max_images": listings.MAX_IMAGES,
            "max_upload_mb": settings.max_upload_size_mb,
            "report_window_h": int(claims.AFTERWARDS.total_seconds() // 3600),
        },
    }


class _ActiveCounts:
    """Offers per governorate, counted at most once a minute per process."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}
        self._until = 0.0
        self._lock = threading.Lock()

    def get(self, db: Db) -> dict[str, int]:
        with self._lock:
            if self._until <= time.monotonic():
                rows = db.execute(
                    select(Listing.governorate, func.count())
                    .where(Listing.status == "active", Listing.pickup_end > clock.utcnow())
                    .group_by(Listing.governorate)
                )
                self._counts = {row[0]: row[1] for row in rows}
                self._until = time.monotonic() + 60
            return self._counts

    def clear(self) -> None:
        self._until = 0.0


active_counts = _ActiveCounts()


@router.get("/governorates", response_model=list[GovernorateOut])
def get_governorates(db: Db) -> Any:
    counts = active_counts.get(db)
    return [
        {
            "code": g.code,
            "name_ar": g.name_ar,
            "name_en": g.name_en,
            "center": {"lat": g.lat, "lng": g.lng},
            "bbox": tuple(round(v, 6) for v in outlines()[g.code].bounds),
            "active_count": counts.get(g.code, 0),
        }
        for g in GOVERNORATES.values()
    ]


@router.get("/categories", response_model=list[CategoryOut])
def get_categories() -> Any:
    return [
        {
            "slug": c.slug,
            "name_ar": c.name_ar,
            "name_en": c.name_en,
            "price_hint_max": c.price_hint_max,
        }
        for c in CATEGORIES
    ]


@router.get("/geo/coverage", response_model=CoverageOut)
def get_coverage(lat: Latitude, lng: Longitude) -> Any:
    found = coverage(lat, lng, settings.supported_countries)
    country = found.country
    return {
        "supported": found.supported,
        "country_code": country.code if country else None,
        "country_name_ar": country.name_ar if country else None,
        "country_name_en": country.name_en if country else None,
        "governorate": found.governorate,
    }


@router.get("/geo/places", response_model=list[PlaceOut])
def get_places(
    q: Annotated[str | None, Query(min_length=2, max_length=80)] = None,
    governorate: GovernorateCode | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Any:
    return [
        {
            "id": place.id,
            "name_ar": place.name_ar,
            "name_en": place.name_en,
            "governorate": place.governorate,
            "lat": place.lat,
            "lng": place.lng,
        }
        for place in find_places(q, governorate, limit)
    ]
