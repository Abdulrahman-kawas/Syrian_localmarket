"""Section 4: ``Config``."""

from __future__ import annotations

from typing import Literal

from app.core.types import Ts
from app.schemas.common import Out


class AppInfo(Out):
    name_ar: str
    name_en: str
    min_version: str


class Features(Out):
    push: bool
    whatsapp: bool
    email: bool
    ai: bool
    delivery: bool
    shipping: bool


class SignIn(Out):
    """Which ways in are on (contract 18.1)."""

    google_client_id: str | None
    email: bool
    password: bool


class MapSource(Out):
    provider: Literal["openfreemap", "selfhosted", "maptiler", "none"]
    tilejson_url: str | None
    glyphs_url: str | None
    attribution: str


class PublicKey(Out):
    kid: int
    key: str


class Currency(Out):
    code: str
    label_ar: str
    label_en: str


class Limits(Out):
    min_discount_percent: int
    free_hold_minutes_default: int
    max_images: int
    max_upload_mb: int
    report_window_h: int


class ConfigOut(Out):
    app: AppInfo
    server_time: Ts
    features: Features
    sign_in: SignIn
    map: MapSource
    qr_public_keys: list[PublicKey]
    supported_countries: list[str]
    default_governorate: str
    currency: Currency
    limits: Limits
