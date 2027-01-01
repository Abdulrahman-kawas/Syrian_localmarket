"""What the market shows, written by app.worker (contract 14.5).

``market_facts`` has one row for every offer that ended, without whose it was. A calendar
month is closed once: its figures go into ``market_groups`` and never change again, so
that two exports of the same month cannot be compared for a difference.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import exists, func, insert, or_, select, text, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.arabic import phrase
from app.models import Claim, Listing, MarketFact, MarketMonth, Product
from app.reference import LIVE_STATES

BATCH = 500
# A proof made without a connection may still come in for a moment.
SETTLED = timedelta(minutes=10)
_ONE_WORKER = text("SELECT pg_try_advisory_xact_lock(7420615003)")

# ``unit_label`` is typed freely and could hold a name or a number: of it only a word from
# this list is kept, in one spelling.
_UNITS = {
    phrase(word): words[0]
    for words in (
        ("كيلو", "كغ", "كيلوغرام", "kg", "kilo", "kilogram"),
        ("غرام", "غ", "g", "gram", "grams"),
        ("لتر", "ليتر", "l", "liter", "litre"),
        ("ربطة", "ربطات", "bundle", "pack"),
        ("صندوق", "صناديق", "كرتونة", "كرتون", "box", "carton", "crate"),
        ("علبة", "علب", "can", "tin", "jar", "مرطبان"),
        ("كيس", "أكياس", "bag"),
        ("شوال", "sack"),
        ("قطعة", "قطع", "حبة", "حبات", "piece", "pieces"),
        ("وجبة", "وجبات", "صحن", "meal", "meals", "plate", "portion"),
        ("صينية", "صواني", "tray"),
        ("سندويشة", "سندويش", "sandwich"),
        ("رغيف", "أرغفة", "loaf"),
        ("باقة", "ضمة", "bunch"),
        ("دزينة", "dozen"),
    )
    for word in words
}


# "Half a kilo" is no kilo: a price for it would be half of what it seems.
_PARTS = {phrase(word) for word in ("نص", "نصف", "ربع", "تلت", "ثلث", "half", "quarter", "third")}


def unit_word(label: str | None) -> str | None:
    words = phrase(label or "").split()
    if _PARTS & set(words):
        return None
    for word in words:
        if word in _UNITS:
            return _UNITS[word]
    return None


# --- One row per offer --------------------------------------------------------
def write_facts(db: Session, limit: int = BATCH) -> int:
    now = clock.utcnow()
    waits = exists().where(Claim.listing_id == Listing.id, Claim.state.in_(LIVE_STATES))
    offers = db.execute(
        select(Listing, Product.unit_label.label("product_unit"))
        .outerjoin(Product, Product.id == Listing.product_id)
        # The worker knows by now which product the title means.
        .where(~Listing.fact_written, Listing.title_counted, Listing.pickup_end < now - SETTLED)
        .where(~waits)
        .order_by(Listing.pickup_end)
        .limit(limit)
        .with_for_update(of=Listing, skip_locked=True, key_share=True)
    ).all()
    if not offers:
        db.commit()
        return 0
    ids = [offer.Listing.id for offer in offers]
    # What was handed over and is not disputed.
    done = (Claim.state == "completed") & or_(Claim.disputed_at.is_(None), Claim.counted)
    claims = {
        row.listing_id: row
        for row in db.execute(
            select(
                Claim.listing_id,
                func.min(Claim.created_at).label("first"),
                func.count().filter(done).label("handovers"),
                func.coalesce(func.sum(Claim.quantity).filter(done), 0).label("handed"),
                func.max(Claim.completed_at).filter(done).label("last"),
            )
            .where(Claim.listing_id.in_(ids))
            .group_by(Claim.listing_id)
        )
    }
    db.execute(
        insert(MarketFact),
        [_fact(row.Listing, row.product_unit, claims.get(row.Listing.id)) for row in offers],
    )
    db.execute(
        update(Listing)
        .where(Listing.id.in_(ids))
        .values(fact_written=True)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return len(offers)


def _fact(offer: Listing, product_unit: str | None, claims: Any) -> dict[str, Any]:
    published = offer.created_at.astimezone(clock.LOCAL_TZ)

    def minutes_to(moment: datetime | None) -> int | None:
        return int((moment - offer.created_at).total_seconds() // 60) if moment else None

    return {
        "day": published.date(),
        "hour": published.hour,
        "governorate": offer.governorate,
        "area_ar": offer.area_ar,
        "area_en": offer.area_en,
        "provider_kind": offer.provider_kind,
        "category": offer.category,
        "product_id": offer.product_id,
        "offer_type": offer.offer_type,
        "price": offer.price,
        "original_price": offer.original_price,
        "discount_percent": offer.discount_percent,
        "unit": product_unit or unit_word(offer.unit_label),
        "quantity": offer.qty_total,
        "handed": claims.handed if claims else 0,
        "handovers": claims.handovers if claims else 0,
        "minutes_to_first": minutes_to(claims.first) if claims else None,
        "minutes_to_last": minutes_to(claims.last) if claims else None,
        "days_to_expiry": (
            (offer.expiry_date - published.date()).days if offer.expiry_date else None
        ),
    }


# --- Closed months ------------------------------------------------------------
def month_after(month: date) -> date:
    return (month.replace(day=28) + timedelta(days=4)).replace(day=1)


# First every giver's own share of every group, then the groups. The giver, who is a person
# and not a shop, stays inside this statement.
_CLOSE = text("""
    WITH offer AS (
        SELECT provider.owner_id AS giver, listing.category, listing.product_id,
               listing.governorate, listing.area_ar, listing.area_en,
               (listing.created_at AT TIME ZONE 'Asia/Damascus')::date AS day,
               listing.qty_total, listing.price, listing.discount_percent,
               taken.handovers, taken.handed
        FROM listings AS listing
        JOIN providers AS provider ON provider.id = listing.provider_id
        CROSS JOIN LATERAL (
            SELECT count(*) AS handovers, coalesce(sum(claim.quantity), 0) AS handed
            FROM claims AS claim
            WHERE claim.listing_id = listing.id AND claim.state = 'completed'
              AND (claim.disputed_at IS NULL OR claim.counted)
        ) AS taken
        WHERE listing.created_at >= :begins AND listing.created_at < :ends
    ),
    share AS (
        SELECT CASE
                   WHEN GROUPING(product_id) = 0 THEN 'product'
                   WHEN GROUPING(category) = 0 THEN 'category'
                   WHEN GROUPING(governorate) = 0 THEN 'area'
                   ELSE 'day'
               END AS grouping,
               giver, category, product_id, governorate, area_ar, area_en, day,
               count(*) AS offers, sum(handovers) AS handovers,
               sum(qty_total) AS quantity, sum(handed) AS handed,
               count(price) AS priced, coalesce(sum(price), 0) AS price_total,
               coalesce(sum(discount_percent) FILTER (WHERE price IS NOT NULL), 0)
                   AS discount_total
        FROM offer
        GROUP BY GROUPING SETS (
            (giver, category, product_id),
            (giver, category),
            (giver, governorate, area_ar, area_en),
            (giver, day)
        )
    )
    INSERT INTO market_groups (
        month, grouping, category, product_id, governorate, area_ar, area_en, day,
        offers, handovers, quantity, handed, priced, price_total, discount_total,
        givers, sellers, top_offers, top_handovers, top_quantity, top_handed, top_priced
    )
    SELECT :month, share.grouping, category, product_id, governorate, area_ar, area_en, day,
           sum(offers), sum(handovers), sum(quantity), sum(handed), sum(priced),
           sum(price_total), sum(discount_total),
           count(*), count(*) FILTER (WHERE priced > 0),
           max(offers), max(handovers), max(quantity), max(handed), max(priced)
    FROM share
    GROUP BY share.grouping, category, product_id, governorate, area_ar, area_en, day
    """)


def close_months(db: Session) -> int:
    """Close every month that is over and whose last offer has ended, oldest first."""
    closed = 0
    while (month := _next_month(db)) and _close(db, month):
        closed += 1
    db.commit()
    return closed


def _next_month(db: Session) -> date | None:
    last = db.scalar(select(func.max(MarketMonth.month)))
    if last:
        return month_after(last)
    first = db.scalar(select(func.min(Listing.created_at)))
    return clock.local_date(first).replace(day=1) if first else None


def _close(db: Session, month: date) -> bool:
    begins, ends = clock.start_of_day(month), clock.start_of_day(month_after(month))
    # A day later, so that nothing that was being saved at midnight is missed.
    if clock.utcnow() < ends + timedelta(days=1) or not db.scalar(_ONE_WORKER):
        return False
    if db.scalar(select(exists().where(MarketMonth.month == month))):
        return False  # another worker was faster
    unfinished = select(
        exists().where(~Listing.fact_written, Listing.created_at < ends)  # nearly empty index
    )
    if db.scalar(unfinished):
        return False
    db.execute(_CLOSE, {"month": month, "begins": begins, "ends": ends})
    db.add(MarketMonth(month=month))
    db.commit()
    return True
