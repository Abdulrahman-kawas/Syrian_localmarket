"""Section 23: portions one person pays for and another takes."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.types import Money, MoneyIn, Ts, TsIn
from app.reference import (
    CategorySlug,
    Contains,
    ExpiryClass,
    ListingStatus,
    PaidEnd,
    PaidState,
    PayWay,
)
from app.schemas.catalog import PayAccount
from app.schemas.common import Out, ProviderRef, text
from app.schemas.invoices import InvoiceRef


class PaidIn(BaseModel):
    """From an offer with a price, or anything else the shop may have."""

    listing_id: uuid.UUID | None = None
    provider_id: uuid.UUID | None = None
    title: Annotated[str, text(2, 80)] | None = None
    category: CategorySlug | None = None
    quantity: int = Field(ge=1, le=100)
    unit_label: Annotated[str, text(0, 30)] | None = None
    note: Annotated[str, text(0, 300)] | None = None

    @model_validator(mode="after")
    def _one_of_the_two(self) -> PaidIn:
        if self.listing_id:
            if self.provider_id or self.title or self.category or self.unit_label:
                raise ValueError("an offer already says which shop and what")
        elif not (self.provider_id and self.title and self.category):
            raise ValueError("send listing_id, or provider_id with title and category")
        return self


class PriceIn(BaseModel):
    """For all portions together."""

    amount: MoneyIn = Field(gt=0, lt=1_000_000_000)


class SentIn(BaseModel):
    way: PayWay
    reference: Annotated[str, text(0, 60)] | None = None


class GiftIn(BaseModel):
    """The offer people take it from. Without ``pickup_end`` the dates of the offer it was
    paid from stay. Whatever else is left out also comes from there."""

    pickup_start: TsIn | None = None
    pickup_end: TsIn | None = None
    expiry_date: date | None = None
    expiry_class: ExpiryClass | None = None
    category: CategorySlug | None = None
    description: Annotated[str, text(0, 1000)] | None = None
    storage_note: Annotated[str, text(0, 300)] | None = None
    contains: list[Contains] | None = Field(default=None, max_length=10)
    media_ids: list[uuid.UUID] | None = Field(default=None, max_length=5)


class Gift(Out):
    id: uuid.UUID
    status: ListingStatus
    pickup_end: Ts


class PaidOut(Out):
    id: uuid.UUID
    side: Literal["payer", "shop"]
    state: PaidState
    end_reason: PaidEnd | None
    provider: ProviderRef
    # Only for the shop. Nobody else ever learns who paid.
    payer_name: str | None
    listing_id: uuid.UUID | None
    title: str
    category: CategorySlug
    quantity: int
    unit_label: str | None
    amount: Money | None
    currency: Literal["SYP"]
    note: str | None
    sent_way: PayWay | None
    sent_ref: str | None
    # For the payer, from the price until the money has arrived.
    pay_to: list[PayAccount] | None
    phone: str | None
    gift: Gift | None
    taken: int
    # For the shop: the offer cannot go up without new dates.
    needs_dates: bool
    due_at: Ts | None
    created_at: Ts
    received_at: Ts | None
    invoice: InvoiceRef | None


__all__ = ["GiftIn", "PaidIn", "PaidOut", "PriceIn", "SentIn"]
