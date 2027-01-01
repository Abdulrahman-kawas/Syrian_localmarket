"""Section 30: somebody writes in their own words what they look for or want to know."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel

from app.core.types import Money
from app.reference import CategorySlug, GovernorateCode, OfferType
from app.schemas.common import Out, text


class AskIn(BaseModel):
    text: Annotated[str, text(2, 200)]


class Wanted(Out):
    """Filters of the list of offers. ``None`` where nothing was said about it."""

    q: str | None
    category: CategorySlug | None
    offer_type: OfferType | None
    governorate: GovernorateCode | None
    near: bool
    max_price: Money | None
    sort: Literal["nearest", "ending_soon", "newest", "discount"] | None


class AskOut(Out):
    """What was understood. Neither: nothing was."""

    search: Wanted | None
    topics: list[str]
