"""The fixed list of products, the names people type, and what the market shows.

The two fact tables and ``market_groups`` hold nobody: no person, provider or listing, not
even as a number that leads to one (contract 14.5).
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Date,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import At, Base, CreatedAt, Id, one_of
from app.reference import CategorySlug, ExportGroup, NameState


class Product(Base):
    """An entry of the list that people choose from. Only administrators add one."""

    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("category", "key_ar"),
        one_of("category", CategorySlug),
    )

    id: Mapped[Id]
    name_ar: Mapped[str] = mapped_column(String(80))
    name_en: Mapped[str] = mapped_column(String(80))
    # The names as app.core.arabic.phrase folds them, to compare with what people type.
    key_ar: Mapped[str] = mapped_column(String(200))
    key_en: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(20))
    unit_label: Mapped[str | None] = mapped_column(String(30))
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[CreatedAt]


class ProductName(Base):
    """What people call something, once per spelling and category."""

    __tablename__ = "product_names"
    __table_args__ = (
        UniqueConstraint("category", "key"),
        Index("ix_product_names_state", "state", text("uses DESC"), text("id DESC")),
        Index("ix_product_names_product_id", "product_id"),
        Index("ix_product_names_relink", "id", postgresql_where=text("relink")),
        one_of("category", CategorySlug),
        one_of("state", NameState),
    )

    id: Mapped[Id]
    key: Mapped[str] = mapped_column(String(200))
    typed: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(20))
    uses: Mapped[int] = mapped_column(default=0)
    givers: Mapped[int] = mapped_column(default=0)
    first_seen: Mapped[At]
    last_seen: Mapped[At]
    state: Mapped[str] = mapped_column(String(10), default="new")
    product_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("products.id"))
    # The worker still has to carry ``product_id`` over to the listings with this name.
    relink: Mapped[bool] = mapped_column(default=False)


class MarketFact(Base):
    """One offer that ended, without whose it was."""

    __tablename__ = "market_facts"
    __table_args__ = (Index("ix_market_facts_day", "day"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    day: Mapped[date] = mapped_column(Date)
    hour: Mapped[int] = mapped_column(SmallInteger)
    governorate: Mapped[str] = mapped_column(String(5))
    area_ar: Mapped[str] = mapped_column(String(80))
    area_en: Mapped[str] = mapped_column(String(80))
    provider_kind: Mapped[str] = mapped_column(String(20))
    category: Mapped[str] = mapped_column(String(20))
    product_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("products.id"))
    offer_type: Mapped[str] = mapped_column(String(4))
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    discount_percent: Mapped[int | None] = mapped_column(SmallInteger)
    unit: Mapped[str | None] = mapped_column(String(30))
    quantity: Mapped[int]
    handed: Mapped[int]
    handovers: Mapped[int]
    minutes_to_first: Mapped[int | None]
    minutes_to_last: Mapped[int | None]
    days_to_expiry: Mapped[int | None]


class SearchFact(Base):
    """How often something was looked for, and how often there was none."""

    __tablename__ = "search_facts"
    __table_args__ = (
        UniqueConstraint("day", "governorate", "words", postgresql_nulls_not_distinct=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    day: Mapped[date] = mapped_column(Date)
    governorate: Mapped[str | None] = mapped_column(String(5))
    words: Mapped[str] = mapped_column(String(80))
    asked: Mapped[int]
    unmet: Mapped[int]


class MarketGroup(Base):
    """The figures of one group in one closed month. Counted once, never changed."""

    __tablename__ = "market_groups"
    __table_args__ = (
        Index("ix_market_groups_month", "month", "grouping"),
        one_of("grouping", ExportGroup),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    month: Mapped[date] = mapped_column(Date)
    grouping: Mapped[str] = mapped_column(String(8))
    category: Mapped[str | None] = mapped_column(String(20))
    product_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("products.id"))
    governorate: Mapped[str | None] = mapped_column(String(5))
    area_ar: Mapped[str | None] = mapped_column(String(80))
    area_en: Mapped[str | None] = mapped_column(String(80))
    day: Mapped[date | None] = mapped_column(Date)
    offers: Mapped[int]
    handovers: Mapped[int]
    quantity: Mapped[int] = mapped_column(BigInteger)
    handed: Mapped[int] = mapped_column(BigInteger)
    # How many offers had a price, and what those prices and discounts add up to.
    priced: Mapped[int]
    price_total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    discount_total: Mapped[int] = mapped_column(BigInteger)
    # Different givers (people: somebody with five shops is one), and how many of them sold.
    givers: Mapped[int]
    sellers: Mapped[int]
    # What the largest giver of each figure has of it.
    top_offers: Mapped[int]
    top_handovers: Mapped[int]
    top_quantity: Mapped[int] = mapped_column(BigInteger)
    top_handed: Mapped[int] = mapped_column(BigInteger)
    top_priced: Mapped[int]


class MarketMonth(Base):
    """A month whose figures are final, even when there was nothing in it."""

    __tablename__ = "market_months"

    month: Mapped[date] = mapped_column(Date, primary_key=True)
    closed_at: Mapped[CreatedAt]


__all__ = [
    "MarketFact",
    "MarketGroup",
    "MarketMonth",
    "Product",
    "ProductName",
    "SearchFact",
]
