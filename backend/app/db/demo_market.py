"""The demo data of contract section 14: who is verified, who has an alias, what things
are called, and two months of invented figures for the insights page."""

from __future__ import annotations

import io
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from PIL import Image
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.ids import uuid7
from app.db.demo_data import BAKERY, FACTORY, MARKET, REGIONS, SAKBEH, SEARCHES, Food
from app.geo.places import Place
from app.media.upload import process_upload
from app.models import (
    MarketFact,
    MarketGroup,
    MarketMonth,
    Product,
    ProductName,
    Provider,
    SearchFact,
    User,
    Verification,
)
from app.schemas.products import ProductIn
from app.schemas.verification import VerificationIn
from app.services import alias, checks, media, products

Spots = Callable[[str], list[Place]]

# Titles as people type them, and the products an administrator made of them.
PRODUCTS = {
    "خبز عربي، ربطة": ("خبز عربي", "Arabic bread", "ربطة"),
    "كعك بسمسم": ("كعك بسمسم", "Sesame kaak", "قطعة"),
    "بندورة بلدية": ("بندورة", "Tomatoes", "كيلو"),
    "موز طايب": ("موز", "Bananas", "كيلو"),
    "مجدرة برغل": ("مجدرة", "Mujaddara", "صحن"),
    "شوربة عدس": ("شوربة عدس", "Lentil soup", "صحن"),
    "محشي كوسا": ("محشي كوسا", "Stuffed courgettes", "صحن"),
    "برغل بحمص": ("برغل بحمص", "Bulgur with chickpeas", "صحن"),
    "بقلاوة مشكلة": ("بقلاوة", "Baklava", "كيلو"),
    "حلاوة الجبن": ("حلاوة الجبن", "Halawet el-jibn", "كيلو"),
    "جبنة بلدية": ("جبنة بلدية", "Village cheese", "كيلو"),
    "بيض بلدي": ("بيض بلدي", "Free-range eggs", "طبق"),
    "زيت زيتون بكر": ("زيت زيتون", "Olive oil", "لتر"),
    "برتقال أبو صرة": ("برتقال", "Oranges", "كيلو"),
    "زعتر حلبي": ("زعتر", "Zaatar", "كيلو"),
}
ALIASES = {"هدى": "جارة الياسمين", "فاطمة": "أم الخير"}
# Two whole months before the running one, so that there is something to export.
_MONTHS_BEFORE = 2


# --- Verified, waiting, and nearly too late -----------------------------------
def verify(db: Session, admin: User) -> dict[str, int]:
    for turn, region in enumerate(REGIONS.values()):
        if turn % 2 == 0:
            _approve(db, admin, region.bakery)
    for name in ("فرن الشهباء", "معمل معكرونة الغوطة"):
        _approve(db, admin, name)
    damascus = REGIONS["SY-DI"]
    _ask(db, _provider(db, damascus.market), "المحل جنب باب السريجة، وبتلاقونا كل يوم للعصر.")
    late = _provider(db, damascus.special.name)
    late.verify_from = clock.utcnow() - timedelta(days=27)
    db.commit()
    return {
        "verified": len(
            db.scalars(select(Provider.id).where(Provider.checked_at.is_not(None))).all()
        ),
        "waiting": len(db.scalars(select(Verification.id).filter_by(state="pending")).all()),
    }


def _provider(db: Session, name: str) -> Provider:
    return db.scalars(select(Provider).filter_by(name=name).order_by(Provider.id)).first() or (
        _missing(name)
    )


def _missing(name: str) -> Provider:
    raise LookupError(name)


def _approve(db: Session, admin: User, name: str) -> None:
    provider = _provider(db, name)
    if provider.checked_at is None:
        request = _ask(db, provider, None)
        checks.decide(db, admin, request.id, True, None)


def _ask(db: Session, provider: Provider, note: str | None) -> Verification:
    waiting = select(Verification).filter_by(provider_id=provider.id, state="pending")
    found = db.scalars(waiting).first()
    if found:
        return found
    owner = db.get_one(User, provider.owner_id)
    data = VerificationIn(provider_id=provider.id, note=note, media_ids=[_sign(db, owner)])
    checks.submit(db, owner, data)
    return db.scalars(waiting).one()


def _sign(db: Session, owner: User) -> Any:
    """A picture of a shop front, as far as a coloured rectangle can be one."""
    out = io.BytesIO()
    Image.new("RGB", (640, 480), "#c9a227").save(out, "JPEG")
    media_id = uuid7()
    stored = process_upload(out.getvalue(), "image/jpeg", media_id)
    return media.add(db, owner, media_id, stored)["id"]


# --- Names of people and of food ----------------------------------------------
def name_people(db: Session) -> None:
    for first_name, shown in ALIASES.items():
        person = db.scalars(
            select(User).where(User.first_name == first_name).order_by(User.id)
        ).first()
        if person and person.alias is None and alias.changeable_from(person) is None:
            alias.change(db, person, shown)
            db.commit()


def name_products(db: Session, admin: User) -> int:
    """What the worker and an administrator do in the first weeks. The rest still waits."""
    while products.count_titles(db):
        pass
    for typed, (name_ar, name_en, unit) in PRODUCTS.items():
        name = db.scalars(select(ProductName).filter_by(typed=typed, state="new")).first()
        if name:
            data = ProductIn(
                name_ar=name_ar,
                name_en=name_en,
                category=name.category,  # type: ignore[arg-type]
                unit_label=unit,
                from_name_id=name.id,
            )
            products.add(db, admin, data)
    while products.carry_over(db):
        pass
    return len(db.scalars(select(ProductName.id).filter_by(state="new")).all())


# --- What the market did before -----------------------------------------------
def invent_figures(db: Session, spots: Spots) -> int:
    """Two months and the days of this one, once, as if offers had been made all along."""
    if db.scalar(select(MarketMonth.month).limit(1)):
        return 0
    dice = random.Random(14)  # noqa: S311 - only demo figures
    today = clock.today()
    first = today.replace(day=1)
    for _ in range(_MONTHS_BEFORE):
        first = (first - timedelta(days=1)).replace(day=1)
    known = {row.name_ar: row.id for row in db.scalars(select(Product))}
    offers = [
        _past_offer(dice, first + timedelta(days=day), known, spots)
        for day in range((today - first).days)
        for _ in range(dice.randint(10, 18))
    ]
    db.execute(insert(MarketFact), [fact for _, fact in offers])
    by_month: dict[date, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for giver, fact in offers:
        by_month[fact["day"].replace(day=1)].append((giver, fact))
    for month, made in by_month.items():
        if month < today.replace(day=1):
            db.add(MarketMonth(month=month))
            db.execute(insert(MarketGroup), list(_groups(month, made)))
    db.execute(insert(SearchFact), _past_searches(dice, today))
    db.commit()
    return len(offers)


def _past_offer(
    dice: random.Random, day: date, known: dict[str, Any], spots: Spots
) -> tuple[str, dict[str, Any]]:
    code = dice.choice([*REGIONS, "SY-DI", "SY-DI", "SY-RD", "SY-HL", "SY-HL"])
    region = REGIONS[code]
    choices: list[tuple[str, str, tuple[Food, ...]]] = [
        ("bakery", region.bakery, BAKERY),
        ("produce", region.market, MARKET),
        (region.kitchen.kind, region.kitchen.name, region.kitchen.foods),
        (region.special.kind, region.special.name, region.special.foods),
        *(("individual", name, SAKBEH) for name in region.neighbours),
    ]
    if code == "SY-RD":
        choices.append(("factory", "معمل معكرونة الغوطة", (FACTORY,)))
    kind, name, foods = dice.choice(choices)
    food = dice.choice(foods)
    # Every shop of the demo stands for three like it, or the export would hide them all.
    giver = f"{code} {name} {dice.randint(1, 3)}"
    place = dice.choice(spots(code)[:4])
    handed = min(food.quantity, round(food.quantity * dice.triangular(0, 1.15, 0.8)))
    each = 1 if food.price is None else max(1, food.quantity // 12)
    first_claim = dice.randint(2, 90)
    price = original = percent = None
    if food.price is not None and food.original is not None:
        price = Decimal(food.price) + dice.randint(-10, 10)
        original = Decimal(food.original)
        percent = int((original - price) / original * 100)
    made = PRODUCTS.get(food.title)
    return giver, {
        "day": day,
        "hour": min(22, max(6, round(dice.gauss(15, 3.5)))),
        "governorate": code,
        "area_ar": place.name_ar,
        "area_en": place.name_en,
        "provider_kind": kind,
        "category": food.category,
        "product_id": known.get(made[0]) if made else None,
        "offer_type": "free" if price is None else "sale",
        "price": price,
        "original_price": original,
        "discount_percent": percent,
        "unit": made[2] if made else None,
        "quantity": food.quantity,
        "handed": handed,
        "handovers": -(-handed // each),
        "minutes_to_first": first_claim if handed else None,
        "minutes_to_last": first_claim + dice.randint(10, 240) if handed else None,
        "days_to_expiry": food.use_by_days or food.best_before_days,
    }


def _groups(month: date, offers: list[tuple[str, dict[str, Any]]]) -> Iterable[dict[str, Any]]:
    """The same sums that app.services.market makes when it closes a month."""
    shares: dict[tuple[Any, ...], dict[str, Counter[str]]] = defaultdict(
        lambda: defaultdict(Counter)
    )
    empty = dict.fromkeys(
        ("category", "product_id", "governorate", "area_ar", "area_en", "day"), None
    )
    kinds = {
        "product": ("category", "product_id"),
        "category": ("category",),
        "area": ("governorate", "area_ar", "area_en"),
        "day": ("day",),
    }
    for giver, fact in offers:
        sold = fact["price"] is not None
        figures = {
            "offers": 1,
            "handovers": fact["handovers"],
            "quantity": fact["quantity"],
            "handed": fact["handed"],
            "priced": int(sold),
            "price_total": fact["price"] or 0,
            "discount_total": fact["discount_percent"] or 0,
        }
        for grouping, names in kinds.items():
            shares[grouping, *(fact[name] for name in names)][giver].update(figures)
    for (grouping, *values), givers in shares.items():
        parts = list(givers.values())
        yield {
            "month": month,
            "grouping": grouping,
            **empty,
            **dict(zip(kinds[grouping], values, strict=True)),
            **{name: sum(part[name] for part in parts) for name in figures},
            "givers": len(parts),
            "sellers": sum(1 for part in parts if part["priced"]),
            **{
                f"top_{name}": max(part[name] for part in parts)
                for name in ("offers", "handovers", "quantity", "handed", "priced")
            },
        }


def _past_searches(dice: random.Random, today: date) -> list[dict[str, Any]]:
    rows = []
    for days in range(45):
        for words, often in SEARCHES.items():
            for code in dice.sample(list(REGIONS), 3):
                asked = dice.randint(1, 9)
                rows.append(
                    {
                        "day": today - timedelta(days=days),
                        "governorate": code,
                        "words": words,
                        "asked": asked,
                        "unmet": round(asked * often),
                    }
                )
    return rows
