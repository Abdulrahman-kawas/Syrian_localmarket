"""«Tell me»: a shop somebody likes puts something up, and they hear of it (docs/CONTRACT.md
section 29).

The offer itself waits for nobody: it only leaves a note in ``shop_news``, and a job tells
the followers. The first offer is told at once. What the same shop puts up in the quarter of
an hour after that is told together.
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, invalid
from app.geo import distance_km
from app.models import (
    AlertSettings,
    Follow,
    Job,
    Listing,
    Provider,
    ProviderMember,
    ShopNews,
    User,
)
from app.reference import INDIVIDUAL
from app.schemas.alerts import AlertsPatch
from app.services import blocks, shops
from app.services.notices import enqueue, notify

MAX_SHOPS = 50  # one person
KM = 10  # until they choose another distance
PAUSE = timedelta(minutes=15)
_LOST = timedelta(hours=1)  # a job that has not come by then never will
_CHUNK = 1_000
_LEASE = timedelta(seconds=90)


# --- What somebody has chosen -------------------------------------------------
def of(db: Session, user: User) -> dict[str, Any]:
    chosen = _settings(db, user)
    liked = db.scalars(
        select(Provider)
        .join(Follow, Follow.provider_id == Provider.id)
        .where(Follow.user_id == user.id, Provider.suspended_at.is_(None))
        .order_by(Follow.created_at.desc(), Provider.id)
    ).all()
    here = None
    if chosen.lat is not None and chosen.lng is not None:
        here = {"lat": chosen.lat, "lng": chosen.lng}
    return {
        "on": chosen.is_on,
        "km": chosen.km,
        "point": here,
        "shops": [_away(pin, here, chosen.km) for pin in shops.pins(db, user, liked)],
        "max_shops": MAX_SHOPS,
    }


def _settings(db: Session, user: User) -> AlertSettings:
    return db.get(AlertSettings, user.id) or AlertSettings(user_id=user.id, is_on=True, km=KM)


def _away(pin: dict[str, Any], here: dict[str, float] | None, km: int) -> dict[str, Any]:
    if here is None:
        return {**pin, "distance_m": None, "within": True}
    metres = distance_km(here["lat"], here["lng"], pin["lat"], pin["lng"]) * 1000
    # The point is only known to about a hundred metres.
    return {**pin, "distance_m": round(metres / 100) * 100, "within": metres <= km * 1000}


def change(db: Session, user: User, patch: AlertsPatch) -> dict[str, Any]:
    from app.services.providers import syrian_point  # it needs this module itself

    given = patch.model_fields_set
    values: dict[str, Any] = {}
    for field, column in (("on", "is_on"), ("km", "km")):
        if field in given:
            value = getattr(patch, field)
            if value is None:
                raise invalid(field, "cannot be empty")
            values[column] = value
    if "point" in given:
        values |= {"lat": None, "lng": None}
        if patch.point:
            syrian_point(patch.point.lat, patch.point.lng)
            # About a hundred metres are enough for distances from a kilometre on.
            values |= {"lat": round(patch.point.lat, 3), "lng": round(patch.point.lng, 3)}
    if values:
        fresh = {"user_id": user.id, "is_on": True, "km": KM, **values}
        db.execute(
            insert(AlertSettings)
            .values(**fresh)
            .on_conflict_do_update(index_elements=[AlertSettings.user_id], set_=values)
        )
        db.commit()
    return of(db, user)


def follow(db: Session, user: User, provider_id: uuid.UUID) -> dict[str, Any]:
    shop = db.get(Provider, provider_id)
    if shop is None or shop.suspended_at:
        raise AppError("NOT_FOUND")
    if shop.kind == INDIVIDUAL:
        raise invalid("provider_id", "only shops, never a home")
    if db.get(ProviderMember, (provider_id, user.id)):
        raise invalid("provider_id", "this is your own shop")
    apart = blocks.between(user.id, shop.id, shop.owner_id, shop.kind)
    if db.scalar(select(apart)):
        raise AppError("BLOCKED")
    if db.get(Follow, (user.id, provider_id)) is None:
        mine = select(func.count()).select_from(Follow).where(Follow.user_id == user.id)
        if (db.scalar(mine) or 0) >= MAX_SHOPS:
            raise AppError("FOLLOW_LIMIT", max=MAX_SHOPS)
        db.execute(
            insert(Follow)
            .values(user_id=user.id, provider_id=provider_id, created_at=clock.utcnow())
            .on_conflict_do_nothing()
        )
        db.commit()
    return of(db, user)


def unfollow(db: Session, user: User, provider_id: uuid.UUID) -> dict[str, Any]:
    forget(db, user.id, provider_id)
    db.commit()
    return of(db, user)


def forget(db: Session, user_id: uuid.UUID, provider_id: uuid.UUID) -> None:
    """One shop less. The caller commits."""
    db.execute(delete(Follow).where(Follow.user_id == user_id, Follow.provider_id == provider_id))


def leave(db: Session, user: User, owned: list[uuid.UUID]) -> None:
    """The account goes: what they chose, their point, and whoever liked their shops."""
    db.execute(delete(Follow).where(or_(Follow.user_id == user.id, Follow.provider_id.in_(owned))))
    db.execute(delete(AlertSettings).where(AlertSettings.user_id == user.id))
    db.execute(delete(ShopNews).where(ShopNews.provider_id.in_(owned)))


# --- A shop puts something up -------------------------------------------------
def put_up(db: Session, listing: Listing) -> None:
    """Leave a note for whoever likes this shop. The caller commits."""
    if listing.provider_kind == INDIVIDUAL:
        return
    if not db.scalar(select(exists().where(Follow.provider_id == listing.provider_id))):
        return
    note = insert(ShopNews).values(provider_id=listing.provider_id, listing_ids=[listing.id])
    due_at, told_at = db.execute(
        note.on_conflict_do_update(
            index_elements=[ShopNews.provider_id],
            set_={"listing_ids": ShopNews.listing_ids.op("||")(note.excluded.listing_ids)},
        ).returning(ShopNews.due_at, ShopNews.told_at)
    ).one()
    now = clock.utcnow()
    if due_at and due_at > now - _LOST:
        return  # somebody is on the way already, and takes this one along
    due = max(now, told_at + PAUSE) if told_at else now
    db.execute(
        update(ShopNews)
        .where(ShopNews.provider_id == listing.provider_id)
        .values(due_at=due)
        .execution_options(synchronize_session=False)
    )
    enqueue(db, "shop_news", {"provider_id": str(listing.provider_id)}, at=due)


def spread(db: Session, job: Job) -> None:
    """Tell the followers, a thousand at a time. What has been done is kept in the job, so
    nobody is told twice and nobody is left out when it stops halfway."""
    shop_id = uuid.UUID(job.payload["provider_id"])
    if "listing_ids" not in job.payload:
        _take(db, job, shop_id)
    shop = db.get(Provider, shop_id)
    while shop and not shop.suspended_at:
        news = _news(db, shop, job.payload["listing_ids"])
        people = _whom(db, shop, uuid.UUID(job.payload["after"])) if news else []
        if not people:
            return
        notify(db, people, "shop_news", **news)
        job.payload = {**job.payload, "after": str(people[-1])}
        job.run_at = clock.utcnow() + _LEASE
        db.commit()


def _take(db: Session, job: Job, shop_id: uuid.UUID) -> None:
    waiting = db.get(ShopNews, shop_id, with_for_update=True)
    found = [str(listing_id) for listing_id in waiting.listing_ids] if waiting else []
    job.payload = {**job.payload, "listing_ids": found, "after": str(uuid.UUID(int=0))}
    if waiting:
        waiting.listing_ids, waiting.due_at, waiting.told_at = [], None, clock.utcnow()
    db.commit()


def _news(db: Session, shop: Provider, listing_ids: list[str]) -> dict[str, Any]:
    """The newest offer that is still there, and how many there are. Empty: none is."""
    found = db.scalars(
        select(Listing)
        .where(
            Listing.id.in_([uuid.UUID(listing_id) for listing_id in listing_ids]),
            Listing.status == "active",
            Listing.pickup_end > clock.utcnow(),
        )
        .order_by(Listing.id.desc())
    ).all()
    if not found:
        return {}
    return {
        "provider_id": shop.id,
        "listing_id": found[0].id,
        "name": shop.name,
        "title": found[0].title,
        "count": len(found),
    }


def _whom(db: Session, shop: Provider, after: uuid.UUID) -> list[uuid.UUID]:
    there = func.ST_MakePoint(shop.lng, shop.lat)
    theirs = func.ST_MakePoint(AlertSettings.lng, AlertSettings.lat)
    near = func.ST_DistanceSphere(theirs, there) <= AlertSettings.km * 1000
    works_there = exists().where(
        ProviderMember.provider_id == shop.id, ProviderMember.user_id == Follow.user_id
    )
    return list(
        db.scalars(
            select(Follow.user_id)
            .join(User, User.id == Follow.user_id)
            .outerjoin(AlertSettings, AlertSettings.user_id == Follow.user_id)
            .where(
                Follow.provider_id == shop.id,
                Follow.user_id > after,
                User.suspended_at.is_(None),
                User.deleted_at.is_(None),
                AlertSettings.is_on.is_not(False),
                or_(AlertSettings.lat.is_(None), near),
                ~works_there,
            )
            .order_by(Follow.user_id)
            .limit(_CHUNK)
        )
    )
