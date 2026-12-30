"""Who gives, what is offered, and its pictures."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    Double,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import At, Base, CreatedAt, Id, one_of
from app.reference import (
    CategorySlug,
    ExpiryClass,
    GovernorateCode,
    ListingStatus,
    MemberRole,
    OfferType,
    PickupPlace,
    ProviderKind,
)


class Provider(Base):
    """A business, or the one ``individual`` provider of a person who gives from home."""

    __tablename__ = "providers"
    __table_args__ = (
        Index(
            "uq_providers_individual",
            "owner_id",
            unique=True,
            postgresql_where=text("kind = 'individual'"),
        ),
        Index("ix_providers_owner_id", "owner_id"),
        Index("ix_providers_name", text("ar_tokens(name::text)"), postgresql_using="gin"),
        one_of("kind", ProviderKind),
        one_of("governorate", GovernorateCode),
        CheckConstraint("(kind = 'individual') = (name IS NULL)", name="name"),
    )

    id: Mapped[Id]
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str | None] = mapped_column(String(80))
    governorate: Mapped[str] = mapped_column(String(5))
    area_ar: Mapped[str] = mapped_column(String(80))
    area_en: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float] = mapped_column(Double)
    lng: Mapped[float] = mapped_column(Double)
    address_note: Mapped[str | None] = mapped_column(String(300))
    phone: Mapped[str | None] = mapped_column(String(16))
    phone_public: Mapped[bool] = mapped_column(default=False)
    photo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))
    handovers_count: Mapped[int] = mapped_column(default=0)
    suspended_at: Mapped[At | None]
    created_at: Mapped[CreatedAt]


class ProviderMember(Base):
    __tablename__ = "provider_members"
    __table_args__ = (one_of("role", MemberRole),)

    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(10))
    added_at: Mapped[CreatedAt]


class Media(Base):
    """An uploaded picture. The three files are named after ``id``."""

    __tablename__ = "media"

    id: Mapped[Id]
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    width: Mapped[int] = mapped_column(SmallInteger)
    height: Mapped[int] = mapped_column(SmallInteger)
    color: Mapped[str] = mapped_column(String(7))
    created_at: Mapped[CreatedAt]


_ACTIVE = text("status = 'active'")
_ACTIVE_FREE = text("status = 'active' AND offer_type = 'free'")


class Listing(Base):
    """Food on offer; also the batch every portion of it is traced through.

    ``lat``/``lng`` are the exact pickup point and must never leave the server for a home.
    ``public_lat``/``public_lng`` are what strangers may see. ``geo`` is that public point
    moved by less than a metre so that no two listings are equally far from anybody,
    which lets the feed page by distance alone.
    """

    __tablename__ = "listings"
    __table_args__ = (
        Index("ix_listings_geo", "geo", postgresql_using="gist", postgresql_where=_ACTIVE),
        Index(
            "ix_listings_geo_free", "geo", postgresql_using="gist", postgresql_where=_ACTIVE_FREE
        ),
        Index(
            "ix_listings_governorate_geo",
            "governorate",
            "geo",
            postgresql_using="gist",
            postgresql_where=_ACTIVE,
        ),
        Index(
            "ix_listings_category_geo",
            "category",
            "geo",
            postgresql_using="gist",
            postgresql_where=_ACTIVE,
        ),
        Index(
            "ix_listings_ending",
            "governorate",
            "pickup_end",
            "id",
            postgresql_where=_ACTIVE,
        ),
        Index(
            "ix_listings_newest",
            "governorate",
            text("created_at DESC"),
            text("id DESC"),
            postgresql_where=_ACTIVE,
        ),
        Index(
            "ix_listings_tiles",
            "tile_x",
            "tile_y",
            postgresql_include=["pickup_end", "offer_type", "category"],
            postgresql_where=_ACTIVE,
        ),
        Index("ix_listings_search", "search", postgresql_using="gin", postgresql_where=_ACTIVE),
        Index("ix_listings_provider", "provider_id", text("id DESC")),
        Index(
            "ix_listings_due",
            "pickup_end",
            postgresql_where=text("status IN ('active', 'reserved', 'sold_out')"),
        ),
        UniqueConstraint("created_by", "idempotency_key"),
        one_of("offer_type", OfferType),
        one_of("status", ListingStatus),
        one_of("category", CategorySlug),
        one_of("expiry_class", ExpiryClass),
        one_of("pickup_place", PickupPlace),
        CheckConstraint(
            "qty_reserved >= 0 AND qty_handed >= 0 AND qty_reserved + qty_handed <= qty_total",
            name="stock",
        ),
        CheckConstraint(
            "(offer_type = 'free') = (price IS NULL)"
            " AND (price IS NULL) = (original_price IS NULL)",
            name="price",
        ),
        CheckConstraint("(expiry_date IS NULL) = (expiry_class IS NULL)", name="expiry"),
        CheckConstraint("pickup_end > pickup_start", name="window"),
        {"postgresql_with": {"fillfactor": 85}},
    )

    id: Mapped[Id]
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    idempotency_key: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # Copies of the provider's columns, so the feed reads one table.
    provider_name: Mapped[str | None] = mapped_column(String(80))
    provider_kind: Mapped[str] = mapped_column(String(20))
    offer_type: Mapped[str] = mapped_column(String(4))
    status: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(String(1000))
    storage_note: Mapped[str | None] = mapped_column(String(300))
    contains: Mapped[list[str]] = mapped_column(ARRAY(String(10)), default=list)
    cooked_at: Mapped[At | None]
    media_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    discount_percent: Mapped[int | None] = mapped_column(SmallInteger)
    unit_label: Mapped[str | None] = mapped_column(String(30))
    qty_total: Mapped[int]
    qty_reserved: Mapped[int] = mapped_column(default=0)
    qty_handed: Mapped[int] = mapped_column(default=0)
    feeds_people: Mapped[int | None] = mapped_column(SmallInteger)
    max_per_person: Mapped[int | None]
    expiry_date: Mapped[date | None]
    expiry_class: Mapped[str | None] = mapped_column(String(11))
    pickup_start: Mapped[At]
    pickup_end: Mapped[At]
    hold_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    pickup_place: Mapped[str] = mapped_column(String(10))
    auto_accept: Mapped[bool]
    # Requests in a row that the giver let run out; two pause the listing.
    silent_count: Mapped[int] = mapped_column(SmallInteger, default=0)
    lat: Mapped[float] = mapped_column(Double)
    lng: Mapped[float] = mapped_column(Double)
    public_lat: Mapped[float] = mapped_column(Double)
    public_lng: Mapped[float] = mapped_column(Double)
    geo: Mapped[WKBElement] = mapped_column(
        Geography("POINT", srid=4326, spatial_index=False), nullable=False
    )
    governorate: Mapped[str] = mapped_column(String(5))
    area_ar: Mapped[str] = mapped_column(String(80))
    area_en: Mapped[str] = mapped_column(String(80))
    address_note: Mapped[str | None] = mapped_column(String(300))
    # Position on a 2^20 grid; shifted right it names the map tile of any zoom.
    tile_x: Mapped[int]
    tile_y: Mapped[int]
    search: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "ar_tokens(((((title)::text || ' '::text) || (COALESCE(provider_name, ''::character"
            " varying))::text) || ' '::text) || (COALESCE(description, ''::character"
            " varying))::text)",
            persisted=True,
        ),
        deferred=True,
    )
    created_at: Mapped[CreatedAt]

    @property
    def available(self) -> int:
        return self.qty_total - self.qty_reserved - self.qty_handed


class LegacyRow(Base):
    """Rows of the first version of the app that have no place in this one."""

    __tablename__ = "legacy_rows"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
