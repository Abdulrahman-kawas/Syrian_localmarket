"""Portions one person pays for and another takes (docs/CONTRACT.md section 23)."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy import text as sql
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import At, Base, CreatedAt, Id, one_of
from app.reference import CategorySlug, PaidEnd, PaidState, PayWay


class PaidForward(Base):
    """What a payer and a shop agreed on. The money goes from one to the other; we only
    write down what each of them says about it."""

    __tablename__ = "paid_forwards"
    __table_args__ = (
        Index("ix_paid_forwards_payer", "payer_id", sql("id DESC")),
        Index("ix_paid_forwards_provider", "provider_id", sql("id DESC")),
        Index("ix_paid_forwards_due", "due_at", postgresql_where=sql("due_at IS NOT NULL")),
        UniqueConstraint("payer_id", "idempotency_key"),
        one_of("category", CategorySlug),
        one_of("state", PaidState),
        one_of("end_reason", PaidEnd),
        one_of("sent_way", PayWay),
        CheckConstraint("quantity BETWEEN 1 AND 100", name="quantity"),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("taken_before BETWEEN 0 AND quantity", name="taken"),
        CheckConstraint("(state = 'closed') = (end_reason IS NOT NULL)", name="end"),
        CheckConstraint("(state = 'received') <= (gift_id IS NOT NULL)", name="gift"),
        CheckConstraint("state IN ('asked', 'closed') OR amount IS NOT NULL", name="priced"),
    )

    id: Mapped[Id]
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"))
    payer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    idempotency_key: Mapped[uuid.UUID] = mapped_column(Uuid)
    # The offer it was asked from, when there was one.
    listing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("listings.id"))
    title: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[int]
    # What one portion is: a kilo, a litre, a bag.
    unit_label: Mapped[str | None] = mapped_column(String(30))
    # For all portions together. Null until the shop has said how much.
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    note: Mapped[str | None] = mapped_column(String(300))
    state: Mapped[str] = mapped_column(String(10))
    end_reason: Mapped[str | None] = mapped_column(String(10))
    # What the payer says: how, and the number of the transfer.
    sent_way: Mapped[str | None] = mapped_column(String(10))
    sent_ref: Mapped[str | None] = mapped_column(String(60))
    # The free offer people take it from, and what was taken from the ones before it.
    gift_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("listings.id"), unique=True)
    taken_before: Mapped[int] = mapped_column(default=0, server_default=sql("0"))
    # The shop was told that portions are left and the offer is over.
    told_left: Mapped[bool] = mapped_column(default=False, server_default=sql("false"))
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[CreatedAt]
    received_at: Mapped[At | None]
    closed_at: Mapped[At | None]
    # Until when somebody has to answer or pay. Nobody has to, once money is on its way.
    due_at: Mapped[At | None]


__all__ = ["PaidForward"]
