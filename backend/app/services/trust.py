"""What people may know about somebody before they deal with them (contract 14.1).

Two rules decide everything here. The numbers of a giver count only what was given, so no
page tells whether that person also takes food. What somebody took appears once, added up
with what they gave, to the giver of one of their claims.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import case, delete, func, or_, select, union_all, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.models import Claim, DealPair, Listing, Provider, Report, User
from app.reference import INDIVIDUAL

PEOPLE_ACTIVE, PEOPLE_TRUSTED = 3, 10
UPHELD_COUNTS_FOR = timedelta(days=180)
NO_SHOW_WINDOW = timedelta(days=90)


@dataclass(frozen=True)
class _Record:
    deals: int = 0
    people: int = 0
    last_at: datetime | None = None
    upheld_at: datetime | None = None


# --- How it looks -------------------------------------------------------------
def of_provider(provider: Provider, owner: User) -> dict[str, Any]:
    """The public one: of a business, or of a person as somebody who gives."""
    home = provider.kind == INDIVIDUAL
    proven = owner.phone_verified_at is not None
    return _trust(
        _Record(
            provider.deals_count,
            provider.people_count,
            provider.last_deal_at,
            provider.last_upheld_at,
        ),
        verified=provider.checked_at is not None,
        # The number a business shows is often a landline, which no code can prove.
        phone_confirmed=proven and (home or provider.phone == owner.phone),
        alias=home and owner.alias is not None,
        since=owner.created_at if home else provider.created_at,
    )


def _trust(
    record: _Record, *, verified: bool, phone_confirmed: bool, alias: bool, since: datetime
) -> dict[str, Any]:
    now = clock.utcnow()
    upheld = record.upheld_at is not None and record.upheld_at > now - UPHELD_COUNTS_FOR
    badge = "new"
    if verified and record.people >= PEOPLE_TRUSTED and not upheld:
        badge = "trusted"
    elif record.people >= PEOPLE_ACTIVE:
        badge = "active"
    return {
        "verified": verified,
        "phone_confirmed": phone_confirmed,
        "alias": alias,
        "deals": record.deals,
        "people": record.people,
        "last_deal": _how_long_ago(record.last_at, now),
        "since": clock.start_of_day(clock.local_date(since)),
        "badge": badge,
    }


def _how_long_ago(moment: datetime | None, now: datetime) -> str | None:
    if moment is None:
        return None
    if moment > now - timedelta(days=7):
        return "week"
    return "month" if moment > now - timedelta(days=30) else "older"


def of_takers(db: Session, people: Collection[User]) -> dict[uuid.UUID, dict[str, Any]]:
    """For the giver of a claim only. Given and taken are one number here, sold and free
    too, so it never says how many free meals somebody received."""
    ids = [person.id for person in people]
    if not ids:
        return {}
    home = Provider.kind == INDIVIDUAL
    took = (
        select(
            DealPair.user_id.label("person"),
            case((home, Provider.owner_id), else_=Provider.id).label("other"),
            DealPair.deals,
            DealPair.last_at,
        )
        .join(Provider, Provider.id == DealPair.provider_id)
        .where(DealPair.user_id.in_(ids))
    )
    gave = (
        select(Provider.owner_id, DealPair.user_id, DealPair.deals, DealPair.last_at)
        .join(Provider, Provider.id == DealPair.provider_id)
        .where(home, Provider.owner_id.in_(ids))
    )
    both = union_all(took, gave).subquery()
    records = {
        row.person: row
        for row in db.execute(
            select(
                both.c.person,
                func.sum(both.c.deals).label("deals"),
                func.count(both.c.other.distinct()).label("people"),
                func.max(both.c.last_at).label("last_at"),
            ).group_by(both.c.person)
        )
    }
    upheld = _upheld_against(db, ids)
    found = {}
    for person in people:
        row = records.get(person.id)
        when = upheld.get(person.id)
        found[person.id] = _trust(
            _Record(row.deals, row.people, row.last_at, when) if row else _Record(upheld_at=when),
            verified=person.checked_at is not None,
            phone_confirmed=person.phone_verified_at is not None,
            alias=person.alias is not None,
            since=person.created_at,
        )
    return found


def _upheld_against(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, datetime]:
    """The newest upheld report about these people themselves, not about their business."""
    rows = db.execute(
        select(Report.against_id, func.max(Report.updated_at))
        .join(Listing, Listing.id == Report.listing_id)
        .outerjoin(Claim, Claim.id == Report.claim_id)
        .where(
            Report.against_id.in_(ids),
            Report.status == "resolved",
            or_(
                Listing.provider_kind == INDIVIDUAL,
                Claim.claimant_id == Report.against_id,
            ),
        )
        .group_by(Report.against_id)
    )
    return {row[0]: row[1] for row in rows if row[0]}


def no_shows(db: Session, ids: Collection[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Claims of the last 90 days that people let run out, free or not."""
    if not ids:
        return {}
    rows = db.execute(
        select(Claim.claimant_id, func.count())
        .where(
            Claim.claimant_id.in_(ids),
            Claim.end_reason == "receiver_no_show",
            ~Claim.no_show_excused,
            Claim.closed_at > clock.utcnow() - NO_SHOW_WINDOW,
        )
        .group_by(Claim.claimant_id)
    )
    return {row[0]: row[1] for row in rows}


# --- Counting -----------------------------------------------------------------
def count(db: Session, claim: Claim) -> None:
    """This handover counts from now on. The caller holds the listing and the claim."""
    if claim.counted:
        return
    assert claim.completed_at
    claim.counted = True
    pair = insert(DealPair).values(
        provider_id=claim.provider_id,
        user_id=claim.claimant_id,
        deals=1,
        last_at=claim.completed_at,
    )
    deals = db.scalar(
        pair.on_conflict_do_update(
            index_elements=[DealPair.provider_id, DealPair.user_id],
            set_={
                "deals": DealPair.deals + 1,
                "last_at": func.greatest(DealPair.last_at, pair.excluded.last_at),
            },
        ).returning(DealPair.deals)
    )
    db.execute(
        update(Provider)
        .where(Provider.id == claim.provider_id)
        .values(
            deals_count=Provider.deals_count + 1,
            people_count=Provider.people_count + (1 if deals == 1 else 0),
            last_deal_at=func.greatest(Provider.last_deal_at, claim.completed_at),
        )
        .execution_options(synchronize_session=False)
    )


def discount(db: Session, claim: Claim) -> None:
    """Take a counted handover back, after a dispute about it turned out to be right."""
    if not claim.counted:
        return
    claim.counted = False
    db.flush()
    pair = (DealPair.provider_id == claim.provider_id) & (DealPair.user_id == claim.claimant_id)
    db.execute(select(DealPair).where(pair).with_for_update())
    here = (Claim.provider_id == claim.provider_id) & Claim.counted
    left, last = db.execute(
        select(func.count(), func.max(Claim.completed_at)).where(
            here, Claim.claimant_id == claim.claimant_id
        )
    ).one()
    if left:
        db.execute(update(DealPair).where(pair).values(deals=left, last_at=last))
    else:
        db.execute(delete(DealPair).where(pair))
    db.execute(
        update(Provider)
        .where(Provider.id == claim.provider_id)
        .values(
            deals_count=Provider.deals_count - 1,
            people_count=Provider.people_count - (0 if left else 1),
            last_deal_at=select(func.max(Claim.completed_at)).where(here).scalar_subquery(),
        )
        .execution_options(synchronize_session=False)
    )


def review(db: Session, report: Report) -> None:
    """After a report was settled: bring the badge of the provider it is about up to date."""
    if report.listing_id is None:
        return
    provider_id = select(Listing.provider_id).where(Listing.id == report.listing_id)
    newest = (
        select(func.max(Report.updated_at))
        .join(Listing, Listing.id == Report.listing_id)
        .where(
            Listing.provider_id == Provider.id,
            Report.against_id == Provider.owner_id,
            Report.status == "resolved",
        )
        .correlate(Provider)
        .scalar_subquery()
    )
    db.flush()
    db.execute(
        update(Provider)
        .where(Provider.id == provider_id.scalar_subquery(), Provider.owner_id == report.against_id)
        .values(last_upheld_at=newest)
        .execution_options(synchronize_session=False)
    )
