"""Shops somebody likes, and how they hear of a new offer (docs/CONTRACT.md section 29)."""

from __future__ import annotations

import uuid

from sqlalchemy import ARRAY, CheckConstraint, ForeignKey, Index, SmallInteger, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import At, Base, CreatedAt


class Follow(Base):
    """Somebody wants to hear of this shop. Never a home."""

    __tablename__ = "follows"
    __table_args__ = (Index("ix_follows_provider", "provider_id", "user_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"), primary_key=True)
    created_at: Mapped[CreatedAt]


class AlertSettings(Base):
    """Made with the first change. The point is the person's own and leaves the server only
    for them; it goes with the account."""

    __tablename__ = "alert_settings"
    __table_args__ = (
        CheckConstraint("km BETWEEN 1 AND 40", name="km"),
        CheckConstraint("(lat IS NULL) = (lng IS NULL)", name="point"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    is_on: Mapped[bool]
    km: Mapped[int] = mapped_column(SmallInteger)
    lat: Mapped[float | None]
    lng: Mapped[float | None]


class ShopNews(Base):
    """What a shop has put up and its followers have not been told yet."""

    __tablename__ = "shop_news"

    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"), primary_key=True)
    listing_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid))
    due_at: Mapped[At | None]  # a job is on its way for then
    told_at: Mapped[At | None]


__all__ = ["AlertSettings", "Follow", "ShopNews"]
