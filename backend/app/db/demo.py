"""Fill the database with a small Syria to look at: ``python -m app.db.demo``.

Everything is made through the same services as real offers and handovers, so every rule
and every custody record is real. Run it again whenever offers have run out: what is
still live stays, the rest is posted anew. Refused in production.

The website beside this folder lends its photographs and the streets of the cities.
"""

from __future__ import annotations

import base64
import math
import random
import secrets
import sys
import uuid
from collections.abc import Iterable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core import clock, proof, security
from app.core.config import settings
from app.core.errors import AppError
from app.db import demo_market
from app.db.demo_data import (
    ALEPPO_BAKERY,
    BAKERY,
    FACTORY,
    MARKET,
    PHOTOS,
    REGIONS,
    SAKBEH,
    Food,
)
from app.db.session import SessionLocal
from app.geo import governorate_at
from app.geo import streets as street_data
from app.geo.places import Place, places
from app.media.upload import process_upload
from app.models import Claim, GeoStreet, Listing, Media, Provider, Report, User
from app.reference import INDIVIDUAL, LIVE_STATES
from app.schemas.catalog import ListingInput, ProviderIn
from app.schemas.claims import ClaimIn, HandoverEvent, ReportIn
from app.schemas.common import AddressIn
from app.schemas.messages import ConversationIn, MessageIn
from app.schemas.paid import GiftIn, PaidIn, SentIn
from app.services import claims, handover, listings, media, messages, paid, providers, streets

# The people of the stories. Everybody else is ``p<end of the number>@example.com``.
_MAIL = {
    "900000000": "admin@example.com",
    "900000001": "layla@example.com",
    "900000002": "samia@example.com",
    "900000003": "abdulrahman@example.com",
    "900000004": "yusuf@example.com",
    "900000005": "samer@example.com",
}
PASSWORD = "demo12345"  # noqa: S105 - printed in the README, and refused in production
ADMIN_EMAIL = _MAIL["900000000"]
# An offer that ends sooner than this is posted again.
STILL_GOOD = timedelta(hours=1)
WEBSITE = Path(__file__).resolve().parents[3] / "website"
# A shop stands in the nearest street with a name, if there is one this close.
_STREET_M = 400
_NAMES = uuid.UUID("6f1f4a0e-1d1b-4d53-9a51-0d6c1f0a5e01")


def _key(name: str) -> uuid.UUID:
    """The same number for the same thing in every run."""
    return uuid.uuid5(_NAMES, name)


# --- People -------------------------------------------------------------------
class _People:
    def __init__(self, db: Session) -> None:
        self._db = db
        self._hash = security.hash_password(PASSWORD)

    def get(self, number: str, first_name: str, last_name: str = "الشامي") -> User:
        """The account behind a demo number, fresh again after whatever people tried."""
        phone = f"+963{number}"
        user = self._db.scalars(
            select(User).where(User.phone == phone, User.verified_at.is_not(None))
        ).first()
        if user is None:
            now = clock.utcnow()
            user = User(
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                locale="ar",
                role="user",
                password_hash=self._hash,
                verified_at=now,
                phone_verified_at=now,
            )
            self._db.add(user)
        elif user.role != "admin":
            user.password_hash = self._hash
        user.email = _MAIL.get(number, f"p{number[-4:]}@example.com")
        user.email_verified_at = user.email_verified_at or clock.utcnow()
        user.suspended_at = user.free_paused_until = user.home_claims_paused_until = None
        self._db.flush()
        self._db.execute(
            update(Claim)
            .where(Claim.claimant_id == user.id, Claim.end_reason == "receiver_no_show")
            .values(no_show_excused=True)
        )
        self._db.commit()
        return user

    def admin(self) -> str | None:
        """The administrator, and a new password when none was configured."""
        existed = self._db.scalar(select(User.id).where(User.phone == "+963900000000"))
        admin = self.get("900000000", "المدير", "")
        made = None
        if settings.seed_admin_password or not existed:
            made = settings.seed_admin_password or secrets.token_urlsafe(12)
            admin.password_hash = security.hash_password(made)
        admin.role = "admin"
        self._db.commit()
        return made


# --- Places -------------------------------------------------------------------
def _spots(governorate: str) -> list[Place]:
    """Towns of a governorate, the biggest first."""
    known = [p for p in places() if governorate_at(p.lat, p.lng) == governorate]
    return sorted(known, key=lambda place: place.size)


def _beside(place: Place, name: str) -> tuple[float, float]:
    """A few streets away from the middle, always the same few streets."""
    rng = random.Random(name)  # noqa: S311 - only to spread pins
    for _ in range(20):
        north, east = rng.uniform(-900, 900), rng.uniform(-900, 900)
        lat = round(place.lat + north / 111_320, 6)
        lng = round(place.lng + east / (111_320 * math.cos(math.radians(place.lat))), 6)
        if governorate_at(lat, lng) == place.governorate:
            return lat, lng
    return place.lat, place.lng


def _in_a_street(db: Session, lat: float, lng: float) -> tuple[float, float, dict[str, str]]:
    """In front of a door, not in the middle of a block of houses."""
    found = streets.nearest(db, lat, lng, _STREET_M)
    if found is None or governorate_at(found[1], found[2]) != governorate_at(lat, lng):
        return lat, lng, {"landmark": "عالشارع الرئيسي"}
    name, lat, lng = found
    # Always the same number for the same door.
    return lat, lng, {"street": name, "building": str(1 + round(lat * 1e6) % 60)}


# --- What the website lends ---------------------------------------------------
def _borrow(db: Session, website: Path | None, admin: User) -> None:
    if website is None:
        return
    if (website / "streets").is_dir() and db.scalar(select(GeoStreet.id).limit(1)) is None:
        street_data.store(db, street_data.read_packs(website / "streets"))
    for name in sorted(set(PHOTOS.values())):
        photo = website / "photo" / f"{name}.webp"
        media_id = _key(f"photo {name}")
        if photo.is_file() and db.get(Media, media_id) is None:
            stored = process_upload(photo.read_bytes(), "image/webp", media_id)
            media.add(db, admin, media_id, stored)


def _with_photo(db: Session, listing_id: uuid.UUID, food: Food) -> Listing:
    """Everybody uses the same few photographs, so they belong to the administrator. That
    is why they are put on here and not sent with the offer."""
    listing = db.get_one(Listing, listing_id)
    media_id = _key(f"photo {PHOTOS.get(food.title)}")
    if food.title in PHOTOS and db.get(Media, media_id) is not None:
        listing.media_ids = [media_id]
        db.commit()
    return listing


# --- Giving -------------------------------------------------------------------
def _shop(db: Session, owner: User, kind: str, name: str, where: Place) -> Provider:
    found = db.scalars(select(Provider).filter_by(owner_id=owner.id, name=name)).first()
    if found:
        found.suspended_at = None
        if found.checked_at is None:
            found.verify_from, found.verify_told = clock.utcnow(), None
        db.commit()
        return found
    lat, lng, address = _in_a_street(db, *_beside(where, name))
    data = ProviderIn(
        name=name,
        kind=kind,  # type: ignore[arg-type]
        lat=lat,
        lng=lng,
        address=AddressIn(quarter=where.name_ar, **address),
        phone=owner.phone,
    )
    return db.get_one(Provider, providers.create(db, owner, data)["id"])


def _live(db: Session, provider_id: uuid.UUID | None, title: str) -> Listing | None:
    return db.scalars(
        select(Listing)
        .where(
            Listing.provider_id == provider_id,
            Listing.title == title,
            ~Listing.paid_forward,
            Listing.status.in_(("active", "reserved", "sold_out")),
            Listing.pickup_end > clock.utcnow() + STILL_GOOD,
        )
        .order_by(Listing.id.desc())
        .limit(1)
    ).first()


def _common(food: Food, now: datetime, hours: float) -> dict[str, Any]:
    expiry: dict[str, Any] = {}
    if food.use_by_days:
        expiry = {"expiry_class": "use_by", "expiry_date": _in_days(food.use_by_days)}
    elif food.best_before_days:
        expiry = {"expiry_class": "best_before", "expiry_date": _in_days(food.best_before_days)}
    return {
        "offer_type": "sale" if food.price else "free",
        "title": food.title,
        "category": food.category,
        "quantity": food.quantity,
        "unit_label": food.unit,
        "contains": food.contains,
        "description": food.description,
        "storage_note": food.storage,
        "pickup_start": now - timedelta(minutes=5),
        "pickup_end": now + timedelta(hours=hours),
        **expiry,
    }


def _in_days(days: int) -> str:
    return (clock.today() + timedelta(days=days)).isoformat()


def _sell(
    db: Session, member: User, shop: Provider, food: Food, hours: float, fee: int | None = None
) -> Listing:
    found = _live(db, shop.id, food.title)
    if found:
        return found
    data = ListingInput.model_validate(
        {
            **_common(food, clock.utcnow(), hours),
            "provider_id": shop.id,
            "price": food.price,
            "original_price": food.original,
            "delivery": None if fee is None else {"pickup": True, "fee": fee},
        }
    )
    return _with_photo(db, listings.create(db, member, data, uuid.uuid4())["id"], food)


def _share(db: Session, giver: User, food: Food, where: Place, hours: float) -> Listing:
    """A sakbeh from home."""
    home = db.scalar(select(Provider.id).filter_by(owner_id=giver.id, kind=INDIVIDUAL))
    found = _live(db, home, food.title)
    if found:
        return found
    now = clock.utcnow()
    lat, lng = _beside(where, f"{giver.phone}")
    data = ListingInput.model_validate(
        {
            **_common(food, now, hours),
            "cooked_at": now - timedelta(minutes=70),
            "hold_minutes": 180,
            "feeds_people": 2,
            "lat": lat,
            "lng": lng,
            "address": {
                "quarter": where.name_ar,
                "building": "البناية التانية",
                "landmark": "جنب الجامع",
            },
            "pickup_place": "landmark",
        }
    )
    return _with_photo(db, listings.create(db, giver, data, uuid.uuid4())["id"], food)


def _region(db: Session, people: _People, index: int, code: str) -> None:
    region, spots = REGIONS[code], _spots(code)
    owner = people.get(f"900001{index:02d}1", region.owner)
    shops = [
        ("bakery", region.bakery, BAKERY),
        ("produce", region.market, MARKET),
        (region.kitchen.kind, region.kitchen.name, region.kitchen.foods),
        (region.special.kind, region.special.name, region.special.foods),
    ]
    for turn, (kind, name, foods) in enumerate(shops):
        shop = _shop(db, owner, kind, name, spots[turn % len(spots)])
        for number, food in enumerate(foods):
            # Most stay for days; the kitchens close tonight or tomorrow. What has a real
            # photograph ends today, because lists begin with what ends first.
            hours = 26 + 8 * number if kind == "restaurant" else 60 + 13 * number + 9 * turn
            if food.title in PHOTOS:
                hours = 5 + 2 * number + turn
            # Every second product can also be brought to the door.
            _sell(db, owner, shop, food, hours, 25 if number % 2 == 0 else None)
    for turn, name in enumerate(region.neighbours):
        giver = people.get(f"900001{index:02d}{turn + 2}", name)
        food = SAKBEH[(index * 2 + turn) % len(SAKBEH)]
        _share(db, giver, food, spots[(turn + 1) % len(spots)], 6 + 12 * turn)


# --- Stories ------------------------------------------------------------------
def _damascus_story(db: Session, people: _People) -> str:
    """Layla shares two meals; Samia is on her way to one of them."""
    layla, samia = people.get("900000001", "ليلى"), people.get("900000002", "سامية")
    quarters = [p for p in _spots("SY-DI") if p.size == 3]
    _share(db, layla, Food("مجدرة ليلى", "cooked", quantity=3), quarters[0], 20)
    second = _share(
        db,
        layla,
        Food("كبة لبنية", "cooked", quantity=2, contains=("milk", "meat")),
        quarters[0],
        22,
    )
    claim_id = db.scalar(
        select(Claim.id).where(
            Claim.claimant_id == samia.id,
            Claim.listing_id == second.id,
            Claim.state == "reserved",
            Claim.hold_expires_at > clock.utcnow(),
        )
    )
    try:
        if claim_id is None:
            asked = claims.create(db, samia, ClaimIn(listing_id=second.id), uuid.uuid4(), None)
            claim_id = asked["id"]
            if asked["state"] == "awaiting_giver":
                claims.accept(db, claim_id, layla)
        talk, _ = messages.start(db, samia, ConversationIn(claim_id=claim_id))
        for person, text in (
            (samia, "يسلمو إيديك، بوصل بعد نص ساعة."),
            (layla, "أهلا وسهلا، دقي عليّ لما توصلي."),
        ):
            key = _key(f"{claim_id}{text}")
            messages.send(db, talk["id"], person, MessageIn(client_id=key, content=text))
    except AppError as problem:
        return f"not renewed: {problem.code}"
    return "accepted and open"


def _aleppo_story(db: Session, people: _People) -> None:
    owner, helper = people.get("900000003", "عبد الرحمن"), people.get("900000004", "يوسف")
    shop = _shop(db, owner, "bakery", "فرن الشهباء", _spots("SY-HL")[0])
    providers.add_member(db, shop.id, owner, phone=None, email=helper.email)
    for number, food in enumerate(ALEPPO_BAKERY):
        first = _sell(db, helper if number % 2 else owner, shop, food, 70 + 20 * number)
    # Ten different people have bought there, which is what makes a verified shop trusted.
    if shop.people_count < len(REGIONS):
        for index, region in enumerate(REGIONS.values()):
            buyer = people.get(f"900001{index:02d}3", region.neighbours[1])
            claim = claims.create(db, buyer, ClaimIn(listing_id=first.id), uuid.uuid4(), None)
            handover.finish(db, claim["id"], helper, _proof(claim, "qr"))


def _paid_story(db: Session, people: _People) -> Listing:
    """Samia paid her baker for loaves that others take, and the baker has the money."""
    region, samia = REGIONS["SY-DI"], people.get("900000002", "سامية")
    owner = people.get(f"900001{list(REGIONS).index('SY-DI'):02d}1", region.owner)
    for shop in db.scalars(select(Provider).where(Provider.checked_at.is_not(None))):
        # Nobody can send money to these: they only show where an account stands.
        shop.pay_to = shop.pay_to or [
            {"service": "sham_cash", "label": None, "account": "TEST-0000", "holder": shop.name}
        ]
    db.commit()
    bakery = db.scalars(select(Provider).filter_by(owner_id=owner.id, name=region.bakery)).one()
    food = BAKERY[0]
    found = db.scalars(
        select(Listing).where(
            Listing.provider_id == bakery.id,
            Listing.paid_forward,
            Listing.status.in_(("active", "reserved")),
            Listing.pickup_end > clock.utcnow() + STILL_GOOD,
        )
    ).first()
    if found:
        return found
    source = _live(db, bakery.id, food.title)
    assert source
    asked = paid.ask(db, samia, PaidIn(listing_id=source.id, quantity=5), uuid.uuid4())
    paid.sent(db, asked["id"], samia, SentIn(way="hand"))
    gift = paid.received(db, asked["id"], owner, GiftIn())["gift"]
    return _with_photo(db, gift["id"], food)


def _factory_story(db: Session, people: _People) -> int:
    """400 boxes, six people who took some, each proven in another way."""
    owner = people.get("900000005", "سامر")
    place = next(p for p in _spots("SY-RD") if p.name_en == "Darayya")
    factory = _shop(db, owner, "factory", "معمل معكرونة الغوطة", place)
    batch = _sell(db, owner, factory, FACTORY, 7 * 24 - 1)
    regions = list(REGIONS)
    ways = ("qr", "live_type", "pickup_code", "attest", "live_type", "attest")
    for turn, (method, boxes) in enumerate(zip(ways, (10, 5, 20, 8, 3, 12), strict=True)):
        taker = people.get(f"900001{turn:02d}2", REGIONS[regions[turn]].neighbours[0])
        states = select(Claim.state).where(
            Claim.listing_id == batch.id, Claim.claimant_id == taker.id
        )
        if db.scalar(states.where(Claim.state.in_((*LIVE_STATES, "completed"))).limit(1)):
            continue
        claim = claims.create(
            db, taker, ClaimIn(listing_id=batch.id, quantity=boxes), uuid.uuid4(), None
        )
        handover.finish(db, claim["id"], owner, _proof(claim, method))
        if method == "attest" and turn == 3:  # the other one still waits for an answer
            handover.confirm(db, claim["id"], taker, True, None)
        if turn == 4:
            _complain(db, claim["id"], taker)
    return (
        db.scalar(
            select(func.count()).where(Claim.listing_id == batch.id, Claim.state == "completed")
        )
        or 0
    )


def _proof(claim: dict[str, Any], method: str) -> HandoverEvent:
    now = clock.utcnow()
    step, live_key = proof.step_of(now.timestamp()), proof.live_key(claim["id"])
    kit = claim["proof_kit"]
    proofs = {
        "qr": {
            "qr": proof.qr_text(base64.urlsafe_b64decode(kit["qr_token"] + "=="), live_key, step)
        },
        "live_type": {"number": proof.live_number(live_key, step)},
        "pickup_code": {"code": kit["pickup_code"]},
        "attest": {},
    }
    return HandoverEvent.model_validate(
        {
            "client_event_id": uuid.uuid4(),
            "method": method,
            "occurred_at": now,
            **proofs[method],
        }
    )


def _complain(db: Session, claim_id: uuid.UUID, taker: User) -> None:
    if db.scalar(select(Report.id).where(Report.reporter_id == taker.id).limit(1)) is None:
        note = "كيسين من الكرتونة كانوا مفتوحين."
        claims.report(db, claim_id, taker, ReportIn(kind="not_as_described", note=note))


# --- The whole ----------------------------------------------------------------
def fill(db: Session, website: Path | None = None) -> dict[str, Any]:
    people = _People(db)
    admin_password = people.admin()
    admin = db.scalars(select(User).where(User.email == ADMIN_EMAIL)).one()
    _borrow(db, website, admin)
    for index, code in enumerate(REGIONS):
        _region(db, people, index, code)
    samia = _damascus_story(db, people)
    _aleppo_story(db, people)
    takers = _factory_story(db, people)
    marks = demo_market.verify(db, admin)
    _paid_story(db, people)
    demo_market.name_people(db)
    names = demo_market.name_products(db, admin)
    figures = demo_market.invent_figures(db, _spots)
    now = clock.utcnow()
    live = db.execute(
        select(Listing.governorate, func.count())
        .where(Listing.status == "active", Listing.pickup_end > now)
        .group_by(Listing.governorate)
        .order_by(Listing.governorate)
    ).all()
    return {
        "admin_password": admin_password,
        "samia": samia,
        "takers": takers,
        **marks,
        "names": names,
        "figures": figures,
        "live": {row[0]: row[1] for row in live},
    }


def _lines(result: dict[str, Any]) -> Iterable[str]:
    yield f"Live offers: {sum(result['live'].values())} in {len(result['live'])} governorates"
    yield "  " + "  ".join(f"{code} {count}" for code, count in result["live"].items())
    yield f"Samia's claim on Layla's meal: {result['samia']}"
    yield f"People who collected from the factory: {result['takers']}"
    yield f"Verified: {result['verified']} businesses, {result['waiting']} waiting for an answer"
    yield f"Names of food that wait for the administrator: {result['names']}"
    if result["figures"]:
        yield f"Insights: {result['figures']} invented past offers, so that the page shows something"
    yield ""
    yield "Example accounts. Without an e-mail sender the code to sign in is in the answer;"
    yield f"with PASSWORD_SIGN_IN=all the password {PASSWORD} works too."
    who = (
        "Layla, shares meals in Damascus",
        "Samia, collects one of them",
        "Abd al-Rahman, bakery in Aleppo",
        "Yusuf, works in that bakery",
        "Samer, factory in Rif Dimashq",
    )
    for number, text in enumerate(who, 1):
        yield f"  {_MAIL[f'90000000{number}']:<24} +96390000000{number}  {text}"
    secret = result["admin_password"]
    shown = "from SEED_ADMIN_PASSWORD" if settings.seed_admin_password else secret
    yield f"  {ADMIN_EMAIL:<24} +963900000000  administrator, password: {shown or 'unchanged'}"


def main() -> None:
    if settings.is_production:
        sys.exit("Refusing: demo accounts have a public password and this is production")
    with SessionLocal() as db:
        result = fill(db, WEBSITE)
    print("\n".join(_lines(result)))


if __name__ == "__main__":
    main()
