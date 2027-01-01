"""Who is next when a reservation is not collected (docs/CONTRACT.md section 24)."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index
from sqlalchemy import text as sql
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, Id


class Wait(Base):
    """One person in the line for one offer. The row goes when their turn has come, when
    they leave, or when nothing is left to wait for."""

    __tablename__ = "waits"
    __table_args__ = (
        Index("uq_waits_listing_user", "listing_id", "user_id", unique=True),
        Index("ix_waits_user", "user_id", sql("id DESC")),
    )

    # Made one after the other while the listing is locked, so the ids are the order.
    id: Mapped[Id]
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[CreatedAt]


__all__ = ["Wait"]
