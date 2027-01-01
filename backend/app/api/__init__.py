"""All routes below ``/api/v1``."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api import (
    admin,
    admin_market,
    ask,
    auth,
    carriers,
    claims,
    complaints,
    drafts,
    geo,
    invoices,
    keeper,
    listings,
    media,
    messages,
    paid,
    products,
    providers,
    public,
    reference,
    users,
    verifications,
)
from app.api import map as map_api
from app.core.rate_limit import flood_limit

api_router = APIRouter(dependencies=[Depends(flood_limit)])
for module in (
    reference,
    public,
    auth,
    users,
    providers,
    media,
    drafts,
    ask,
    listings,
    map_api,
    geo,
    carriers,
    claims,
    keeper,
    messages,
    complaints,
    paid,
    invoices,
    products,
    verifications,
    admin,
    admin_market,
):
    api_router.include_router(module.router)
