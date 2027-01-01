"""Invoices (contract, section 27)."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel

from app.core.types import Money, Ts
from app.reference import InvoiceSide, InvoiceType, Locale, ProviderKind, VoidReason
from app.schemas.common import Out, text


class Billing(Out):
    legal_name: str | None
    register_no: str | None
    tax_no: str | None


class BillingIn(BaseModel):
    """What a shop wants on its invoices, besides its name, address and number."""

    legal_name: Annotated[str, text(0, 120)] | None = None
    register_no: Annotated[str, text(0, 40)] | None = None
    tax_no: Annotated[str, text(0, 40)] | None = None


class BillTo(Out):
    name: str
    tax_no: str | None


class BillToIn(BaseModel):
    name: Annotated[str, text(2, 120)]
    tax_no: Annotated[str, text(0, 40)] | None = None


class InvoiceRef(Out):
    """On a reservation or a payment: that there is one."""

    id: uuid.UUID
    number: str
    document: InvoiceType
    voided: bool


class InvoiceSeller(Out):
    id: uuid.UUID
    kind: ProviderKind
    name: str


class InvoicePullOut(Out):
    side: InvoiceSide
    # The shop or the home, for the buyer; the person, for the people of the shop.
    name: str
    lang: Locale
    at: Ts


class InvoiceOut(Out):
    id: uuid.UUID
    side: InvoiceSide
    document: InvoiceType
    number: str
    source: Literal["handover", "paid"]
    claim_id: uuid.UUID | None
    paid_id: uuid.UUID | None
    seller: InvoiceSeller
    buyer_name: str
    title: str
    quantity: int
    unit_label: str | None
    total: Money
    currency: Literal["SYP"]
    issued_at: Ts
    voided_at: Ts | None
    void_reason: VoidReason | None
    code: str
    pulls_count: int
    # The newest first, and no more than twenty.
    pulls: list[InvoicePullOut]


class InvoiceCheck(Out):
    """For whoever holds the sheet: is this one real, and is it still good?"""

    document: InvoiceType
    number: str
    seller_name: str
    total: Money
    currency: Literal["SYP"]
    issued_at: Ts
    voided_at: Ts | None
    void_reason: VoidReason | None


__all__ = [
    "BillTo",
    "BillToIn",
    "Billing",
    "BillingIn",
    "InvoiceCheck",
    "InvoiceOut",
    "InvoiceRef",
]
