"""Shapes used all over the API. Response fields have no defaults on purpose: a service
that forgets one fails its tests instead of sending an incomplete answer."""

from __future__ import annotations

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.types import Ts
from app.reference import ProviderKind

Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]
# PostgreSQL cannot store the character NUL, and nobody types it.
NO_NUL = r"^[^\x00]*$"


def text(minimum: int, maximum: int) -> StringConstraints:
    return StringConstraints(
        strip_whitespace=True, min_length=minimum, max_length=maximum, pattern=NO_NUL
    )


Name = Annotated[str, text(1, 50)]


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Image(Out):
    id: uuid.UUID
    w240: str
    w640: str
    w1280: str
    width: int
    height: int
    color: str


class Area(Out):
    name_ar: str
    name_en: str


class Point(Out):
    lat: float
    lng: float


class PublicPoint(Point):
    exact: bool


class ProviderRef(Out):
    id: uuid.UUID
    name: str | None
    kind: ProviderKind


class Created(Out):
    id: uuid.UUID


class DeviceLocation(BaseModel):
    lat: Latitude
    lng: Longitude
    accuracy_m: float | None = None


__all__ = [
    "Area",
    "Created",
    "DeviceLocation",
    "Image",
    "Latitude",
    "Longitude",
    "Name",
    "Out",
    "Point",
    "ProviderRef",
    "PublicPoint",
    "Ts",
    "text",
]
