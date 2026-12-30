"""Which businesses and people carry the mark "verified", and until when a business may go
on without it (contract 14.3).

The mark is ``checked_at``, on the provider and, for a person, on the account as well;
``listings.provider_checked`` is a copy for the feed. Asking for it and deciding about it
is ``app.services.checks``.
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, delete, exists, func, or_, select, text, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.errors import AppError
from app.core.ids import uuid7
from app.core.types import ts
from app.geo import distance_km
from app.models import Listing, Provider, User, Verification
from app.reference import INDIVIDUAL
from app.services.notices import member_ids, notify

AGAIN_DAYS = 14
MOVED_KM = 0.1
_REMIND_DAYS = (1, 7, 14)


# --- The deadline -------------------------------------------------------------
def verify_by(provider: Provider) -> datetime | None:
    """Until when a business may go on unchecked. None: no deadline."""
    if (
        provider.kind == INDIVIDUAL
        or provider.checked_at
        or provider.verify_from is None
        or settings.business_verify_grace_days < 0
    ):
        return None
    days = provider.verify_days
    return provider.verify_from + timedelta(
        days=settings.business_verify_grace_days if days is None else days
    )


def require_time_left(db: Session, provider: Provider) -> None:
    """Before anything that puts more food on offer. A request that waits stops the clock."""
    deadline = verify_by(provider)
    if deadline is None or deadline > clock.utcnow() or pending(db, provider):
        return
    raise AppError(
        "VERIFICATION_REQUIRED",
        "This business has to be verified first",
        provider_id=str(provider.id),
        verify_by=ts(deadline),
    )


def _deadline() -> Any:
    """``verify_by`` inside a query about ``Provider``."""
    days = func.coalesce(Provider.verify_days, settings.business_verify_grace_days)
    # In hours, so that a change of the clocks moves nothing.
    return Provider.verify_from + func.make_interval(0, 0, 0, 0, days * 24)


def _waits() -> Any:
    return exists().where(Verification.provider_id == Provider.id, Verification.state == "pending")


def offer_is_in_time(now: datetime) -> ColumnElement[bool]:
    """Inside a query about ``Listing``: not of a business past its date."""
    if settings.business_verify_grace_days < 0:
        return true()
    in_time = exists().where(
        Provider.id == Listing.provider_id,
        or_(
            Provider.checked_at.is_not(None),
            Provider.verify_from.is_(None),
            _deadline() > now,
            _waits(),
        ),
    )
    return or_(Listing.provider_kind == INDIVIDUAL, Listing.provider_checked, in_time)


def pending(db: Session, provider: Provider) -> bool:
    """Whether a request waits for an answer; about a home, its person's own."""
    about = (
        Verification.provider_id.is_(None) & (Verification.user_id == provider.owner_id)
        if provider.kind == INDIVIDUAL
        else Verification.provider_id == provider.id
    )
    return bool(db.scalar(select(exists().where(about, Verification.state == "pending"))))


# --- The mark -----------------------------------------------------------------
def catch_up(db: Session, provider: Provider) -> None:
    """An offer posted while the mark changed may carry the old one. After the commit."""
    db.execute(
        update(Listing)
        .where(
            Listing.provider_id == provider.id,
            Listing.status.not_in(("withdrawn", "expired")),
            Listing.provider_checked != (provider.checked_at is not None),
        )
        .values(provider_checked=provider.checked_at is not None)
        .execution_options(synchronize_session=False)
    )
    db.commit()


def _mark_offers(db: Session, provider_id: uuid.UUID, checked: bool) -> None:
    """Offers before their provider, in the order everybody else locks them."""
    open_offers = db.scalars(
        select(Listing.id)
        .where(Listing.provider_id == provider_id, Listing.status.not_in(("withdrawn", "expired")))
        .order_by(Listing.id)
        .with_for_update(key_share=True)
    ).all()
    db.execute(
        update(Listing)
        .where(Listing.id.in_(open_offers))
        .values(provider_checked=checked)
        .execution_options(synchronize_session=False)
    )


def mark_business(db: Session, provider: Provider, when: datetime | None) -> None:
    _mark_offers(db, provider.id, when is not None)
    db.refresh(provider, with_for_update={"key_share": True})
    provider.checked_at = when
    if when is None:
        start_again(provider)


def start_again(provider: Provider) -> None:
    """The mark is gone; two weeks to be checked once more."""
    provider.checked_at = None
    provider.verify_from, provider.verify_days = clock.utcnow(), AGAIN_DAYS
    provider.verify_told = None


def mark_person(db: Session, user: User, when: datetime | None) -> None:
    home = db.scalars(select(Provider).filter_by(owner_id=user.id, kind=INDIVIDUAL)).first()
    if home:
        _mark_offers(db, home.id, when is not None)
        db.refresh(home, with_for_update={"key_share": True})
        home.checked_at = when
    user.checked_at = when


def loses_mark(provider: Provider, changed: set[str]) -> bool:
    """Whether a verified business is no longer the one that was checked."""
    return provider.checked_at is not None and bool(changed & {"name", "kind"})


def ask_to_move(
    db: Session,
    provider: Provider,
    user: User,
    to: tuple[float, float],
    address: dict[str, str | None] | None,
) -> bool:
    """A verified business stays where it was checked until an administrator agrees to the
    new place (contract 19.2). True: that is asked now, and nothing else moves."""
    if to == (provider.lat, provider.lng):
        return False
    if provider.checked_at is None or distance_km(*_checked_place(db, provider), *to) <= MOVED_KM:
        forget_move(db, provider)  # it stands somewhere new now, so the old wish is settled
        return False
    here = (provider.lat, provider.lng)
    move = {
        "from": {"lat": here[0], "lng": here[1]},
        "to": {"lat": to[0], "lng": to[1]},
        "distance_m": round(distance_km(*here, *to) * 1000),
        "address": address,
    }
    waiting = insert(Verification).values(
        id=uuid7(),
        user_id=user.id,
        provider_id=provider.id,
        media_ids=[],
        state="pending",
        move=move,
        submitted_at=clock.utcnow(),
    )
    db.execute(
        waiting.on_conflict_do_update(
            index_elements=[Verification.provider_id],
            index_where=text("state = 'pending' AND provider_id IS NOT NULL"),
            set_={"move": move, "user_id": user.id},
        )
    )
    return True


def forget_move(db: Session, provider: Provider) -> dict[str, Any] | None:
    """Take back what ``ask_to_move`` asked, and say what it was."""
    asked: dict[str, Any] | None = db.scalar(
        delete(Verification)
        .where(
            Verification.provider_id == provider.id,
            Verification.state == "pending",
            Verification.move.is_not(None),
        )
        .returning(Verification.move)
        .execution_options(synchronize_session=False)
    )
    return asked


def _checked_place(db: Session, provider: Provider) -> tuple[float, float]:
    """Not where it stands now, or a business could wander off in small steps."""
    seen = db.execute(
        select(Verification.lat, Verification.lng)
        .where(Verification.provider_id == provider.id, Verification.state == "verified")
        .order_by(Verification.id.desc())
        .limit(1)
    ).first()
    if seen is None or seen.lat is None or seen.lng is None:
        return provider.lat, provider.lng
    return seen.lat, seen.lng


# --- Reminders (app.worker) ---------------------------------------------------
def remind(db: Session, limit: int = 500) -> int:
    """14, 7 and 1 day before a business has to be verified, each once."""
    if settings.business_verify_grace_days < 0:
        return 0
    now = clock.utcnow()
    deadline = _deadline()
    told = func.coalesce(Provider.verify_told, _REMIND_DAYS[-1] + 1)
    due = db.scalars(
        select(Provider)
        .where(
            Provider.kind != INDIVIDUAL,
            Provider.checked_at.is_(None),
            Provider.suspended_at.is_(None),
            or_(
                *((told > step) & (deadline <= now + timedelta(days=step)) for step in _REMIND_DAYS)
            ),
            ~_waits(),
        )
        .order_by(Provider.id)
        .limit(limit)
        .with_for_update(skip_locked=True, key_share=True)
    ).all()
    for provider in due:
        by = verify_by(provider)
        assert by
        days_left = math.ceil((by - now) / timedelta(days=1))
        if days_left <= 0:
            provider.verify_told = 0
            continue
        provider.verify_told = next(days for days in _REMIND_DAYS if days_left <= days)
        notify(
            db,
            member_ids(db, provider.id),
            "verify_reminder",
            provider_id=provider.id,
            name=provider.name,
            days_left=days_left,
            verify_by=ts(by),
        )
    db.commit()
    return len(due)
