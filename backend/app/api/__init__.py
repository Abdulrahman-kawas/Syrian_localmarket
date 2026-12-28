"""All routes below ``/api/v1``."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api import admin, auth, claims, listings, media, messages, providers, reference, users
from app.api import map as map_api
from app.core.rate_limit import flood_limit

api_router = APIRouter(dependencies=[Depends(flood_limit)])
for module in (
    reference,
    auth,
    users,
    providers,
    media,
    listings,
    map_api,
    claims,
    messages,
    admin,
):
    api_router.include_router(module.router)
