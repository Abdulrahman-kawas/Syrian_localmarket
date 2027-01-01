"""What was sold, written down for both sides (docs/CONTRACT.md section 27)."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy import text as sql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import At, Base, CreatedAt, Id, one_of
from app.reference import InvoiceSide, InvoiceType, Locale, VoidReason


class Invoice(Base):
    """One per paid handover, or per payment for somebody else. Everything that is printed is
    in ``content`` as it was at that moment: a shop that moves does not change old sheets."""

    __tablename__ = "invoices"
    __table_args__ = (
        # Every seller counts for themselves, without a gap.
        UniqueConstraint("provider_id", "seq"),
        Index("ix_invoices_buyer", "buyer_id", sql("id DESC")),
        Index("ix_invoices_provider", "provider_id", sql("id DESC")),
        one_of("document", InvoiceType),
        one_of("void_reason", VoidReason),
        CheckConstraint("(voided_at IS NULL) = (void_reason IS NULL)", name="void"),
        CheckConstraint("(claim_id IS NULL) <> (paid_id IS NULL)", name="source"),
        CheckConstraint("total > 0", name="total"),
    )

    id: Mapped[Id]
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"))
    buyer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    seq: Mapped[int]
    document: Mapped[str] = mapped_column(String(7))
    # Printed on the sheet. Who knows it holds the sheet, and may ask whether it is real.
    code: Mapped[str] = mapped_column(String(16), unique=True)
    claim_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("claims.id"), unique=True)
    paid_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("paid_forwards.id"), unique=True)
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    issued_at: Mapped[At]
    voided_at: Mapped[At | None]
    void_reason: Mapped[str | None] = mapped_column(String(8))


class InvoicePull(Base):
    """Somebody took the PDF out: who, when, and in which language."""

    __tablename__ = "invoice_pulls"
    __table_args__ = (
        Index("ix_invoice_pulls_invoice", "invoice_id", sql("id DESC")),
        one_of("side", InvoiceSide),
        one_of("lang", Locale),
    )

    id: Mapped[Id]
    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    side: Mapped[str] = mapped_column(String(6))
    lang: Mapped[str] = mapped_column(String(2))
    created_at: Mapped[CreatedAt]


__all__ = ["Invoice", "InvoicePull"]
