"""Companies that bring an offer from one town to another (docs/CONTRACT.md section 31)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import ARRAY, CheckConstraint, Numeric, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, Id


class Carrier(Base):
    """Written by an administrator and never deleted: reservations point to it."""

    __tablename__ = "carriers"
    __table_args__ = (
        CheckConstraint("days BETWEEN 1 AND 14", name="days"),
        CheckConstraint("cardinality(governorates) > 0", name="governorates"),
    )

    id: Mapped[Id]
    name_ar: Mapped[str] = mapped_column(String(60))
    name_en: Mapped[str] = mapped_column(String(60))
    phone: Mapped[str | None] = mapped_column(String(16))
    # Where it collects and where it brings to.
    governorates: Mapped[list[str]] = mapped_column(ARRAY(String(5)))
    # How long it takes at most, as a rule.
    days: Mapped[int] = mapped_column(SmallInteger)
    to_door: Mapped[bool]
    # It takes the price of the goods at the door and brings it to the seller.
    collects: Mapped[bool]
    cold: Mapped[bool]
    # What it charges from, inside one governorate and into another. For information.
    fee_same: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    fee_other: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    is_on: Mapped[bool]
    created_at: Mapped[CreatedAt]


__all__ = ["Carrier"]
