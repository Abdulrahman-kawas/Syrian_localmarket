"""All routes below ``/api/v1``."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api import admin, auth, claims, listings, users
from app.core.rate_limit import flood_limit

api_router = APIRouter(dependencies=[Depends(flood_limit)])
for module in (auth, users, listings, claims, admin):
    api_router.include_router(module.router)
