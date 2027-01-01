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
    LargeBinary,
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
    VerificationState,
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
        Index(
            "ix_providers_spot",
            text("st_setsrid(st_makepoint(lng, lat), 4326)"),
            postgresql_using="gist",
            postgresql_where=text("kind <> 'individual' AND suspended_at IS NULL"),
        ),
        Index(
            "ix_providers_street_key",
            "street_key",
            postgresql_where=text("street_key IS NOT NULL"),
        ),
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
    # The parts ``address_note`` was written from; null when only that line was typed.
    address: Mapped[dict[str, str | None] | None] = mapped_column(JSONB(none_as_null=True))
    street_key: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(16))
    phone_public: Mapped[bool] = mapped_column(default=False)
    # As for a person (``User.chat_open``), which is what counts for a home.
    chat_open: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    photo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id"))
    # Where a business is paid for portions that go to somebody else: [{service, label,
    # account, holder}]. Only for its people and for whoever pays (contract, section 23).
    pay_to: Mapped[list[dict[str, str | None]] | None] = mapped_column(JSONB(none_as_null=True))
    # What a business wants on its invoices: {legal_name, register_no, tax_no}, as typed.
    billing: Mapped[dict[str, str | None] | None] = mapped_column(JSONB(none_as_null=True))
    # The number of its newest invoice (contract, section 27).
    invoice_seq: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    handovers_count: Mapped[int] = mapped_column(default=0)
    # What was given, to how many people, and when last: only handovers that count (contract
    # 14.1), written with ``deal_pairs`` in the transaction that completes a claim.
    deals_count: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    people_count: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    last_deal_at: Mapped[At | None]
    last_upheld_at: Mapped[At | None]
    # When an administrator checked this business, or the person whose home it is.
    checked_at: Mapped[At | None]
    # A business: since when, and for how many days, it may wait for that check. No days
    # means the operator's setting. ``verify_told`` is the last reminder that was sent.
    verify_from: Mapped[At | None]
    verify_days: Mapped[int | None] = mapped_column(SmallInteger)
    verify_told: Mapped[int | None] = mapped_column(SmallInteger)
    suspended_at: Mapped[At | None]
    created_at: Mapped[CreatedAt]


class DealPair(Base):
    """How often a provider gave to a person, so that friends count as one person."""

    __tablename__ = "deal_pairs"

    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    deals: Mapped[int]
    last_at: Mapped[At]


class Verification(Base):
    """A request to be checked. ``provider_id`` is null when it is about the person."""

    __tablename__ = "verifications"
    __table_args__ = (
        Index(
            "uq_verifications_provider",
            "provider_id",
            unique=True,
            postgresql_where=text("state = 'pending' AND provider_id IS NOT NULL"),
        ),
        Index(
            "uq_verifications_person",
            "user_id",
            unique=True,
            postgresql_where=text("state = 'pending' AND provider_id IS NULL"),
        ),
        Index("ix_verifications_user", "user_id", text("id DESC")),
        Index("ix_verifications_provider", "provider_id", text("id DESC")),
        Index("ix_verifications_state", "state", text("id DESC")),
        one_of("state", VerificationState),
    )

    id: Mapped[Id]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    provider_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("providers.id"))
    register_no: Mapped[str | None] = mapped_column(String(40))
    note: Mapped[str | None] = mapped_column(String(500))
    media_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    state: Mapped[str] = mapped_column(String(10), default="pending")
    reason: Mapped[str | None] = mapped_column(String(500))
    # Where the business stood when it was approved; moving away ends the mark.
    lat: Mapped[float | None] = mapped_column(Double)
    lng: Mapped[float | None] = mapped_column(Double)
    # Only when a verified business asks to stand somewhere else: {from, to, distance_m,
    # address}. Until somebody agrees, it stays where it is.
    move: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    submitted_at: Mapped[CreatedAt]
    decided_at: Mapped[At | None]
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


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


class MediaFile(Base):
    """The files themselves, only with STORAGE_PROVIDER=database."""

    __tablename__ = "media_files"

    name: Mapped[str] = mapped_column(String(80), primary_key=True)
    content_type: Mapped[str] = mapped_column(String(40))
    data: Mapped[bytes] = mapped_column(LargeBinary)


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
            postgresql_include=["pickup_end", "offer_type", "category", "provider_checked"],
            postgresql_where=_ACTIVE,
        ),
        # Reserved, and somebody may wait for it (contract, section 24).
        Index(
            "ix_listings_held",
            "governorate",
            "pickup_end",
            "id",
            postgresql_where=text("status = 'reserved'"),
        ),
        Index("ix_listings_search", "search", postgresql_using="gin", postgresql_where=_ACTIVE),
        Index("ix_listings_provider", "provider_id", text("id DESC")),
        Index(
            "ix_listings_due",
            "pickup_end",
            postgresql_where=text("status IN ('active', 'reserved', 'sold_out')"),
        ),
        # Numbers that are forgotten after the pickup.
        Index(
            "ix_listings_numbers",
            "pickup_end",
            postgresql_where=text("keeper IS NOT NULL OR contact_phone IS NOT NULL"),
        ),
        Index("ix_listings_name", "name_id", postgresql_where=text("name_id IS NOT NULL")),
        # Work that app.worker still has to do; both are nearly empty.
        Index("ix_listings_uncounted", "id", postgresql_where=text("NOT title_counted")),
        Index("ix_listings_no_fact", "pickup_end", postgresql_where=text("NOT fact_written")),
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
    provider_checked: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    offer_type: Mapped[str] = mapped_column(String(4))
    status: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(20))
    # From the fixed list: chosen by the giver, or by an administrator through the title.
    product_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("products.id"))
    product_chosen: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    name_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("product_names.id"))
    title_counted: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    fact_written: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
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
    address: Mapped[dict[str, str | None] | None] = mapped_column(JSONB(none_as_null=True))
    # For whoever has a reservation, when the giver left one.
    contact_phone: Mapped[str | None] = mapped_column(String(16))
    # {name, phone, code} of whoever keeps it for the giver; ``code`` opens their page.
    keeper: Mapped[dict[str, str | None] | None] = mapped_column(JSONB(none_as_null=True))
    # {pickup: bool, fee: "25.00"} when the giver also brings it to people.
    delivery: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # The shipping companies the giver works with, for this offer (section 31).
    carriers: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(Uuid), default=list, server_default=text("'{}'")
    )
    # Free because somebody paid the shop for it. The shop owes these portions.
    paid_forward: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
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

    @property
    def private_place(self) -> bool:
        """A home, or somebody else's place: where it is, only people with a reservation learn."""
        return self.provider_kind == "individual" or self.pickup_place == "third"


class LegacyRow(Base):
    """Rows of the first version of the app that have no place in this one."""

    __tablename__ = "legacy_rows"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
