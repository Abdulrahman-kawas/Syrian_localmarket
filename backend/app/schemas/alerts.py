"""Section 29: shops somebody likes, and how they hear of a new offer."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.common import Latitude, Longitude, Out, Point
from app.schemas.geo import ShopPin

Km = Annotated[int, Field(ge=1, le=40)]


class AlertShop(ShopPin):
    # Null while there is no point to count from; then every chosen shop is near enough.
    distance_m: int | None
    within: bool


class Alerts(Out):
    on: bool
    km: int
    point: Point | None
    shops: list[AlertShop]
    max_shops: int


class AlertPointIn(BaseModel):
    lat: Latitude
    lng: Longitude


class AlertsPatch(BaseModel):
    on: bool | None = None
    km: Km | None = None
    point: AlertPointIn | None = None
