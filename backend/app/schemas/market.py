"""Section 14.5: what administrators see of the market."""

from __future__ import annotations

from datetime import date

from app.core.types import Money
from app.reference import CategorySlug
from app.schemas.common import Area, Out
from app.schemas.products import ProductOut


class ProductFigures(Out):
    product: ProductOut | None
    category: CategorySlug
    offers: int
    handovers: int
    quantity: int
    handed: int
    average_price: Money | None
    average_discount: int | None


class UnmetSearch(Out):
    words: str
    governorate: str | None
    asked: int
    unmet: int


class DayFigures(Out):
    day: date
    offers: int
    free_offers: int
    quantity: int
    handed: int


class AreaFigures(Out):
    governorate: str
    area: Area
    offers: int
    quantity: int
    handed: int


class HourFigures(Out):
    hour: int
    offers: int
    handovers: int


class Insights(Out):
    rows: int
    products: list[ProductFigures]
    unmet_searches: list[UnmetSearch]
    by_day: list[DayFigures]
    by_area: list[AreaFigures]
    by_hour: list[HourFigures]
