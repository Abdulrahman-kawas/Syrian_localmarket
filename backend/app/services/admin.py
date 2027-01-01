"""What administrators may do. Reads of people and every action leave an audit row."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.email import email_key
from app.core.errors import AppError
from app.core.pages import decode_cursor, encode_cursor, page
from app.core.text import ascii_digits, normalize_phone
from app.geo import GOVERNORATES
from app.models import (
    AuditRow,
    Claim,
    Job,
    Listing,
    Notice,
    Provider,
    ProviderMember,
    Report,
    User,
    Verification,
    WorkerBeat,
)
from app.reference import INDIVIDUAL, LIVE_STATES
from app.schemas.admin import NotifyTakersIn
from app.services import accounts, custody, lifecycle, listings, providers, reports, waits
from app.services.audit import audit
from app.services.feed import matches
from app.services.notices import member_ids, notify

METHODS = ("qr", "live_tap", "live_type", "pickup_code", "attest")
MAX_HITS = 30
_OPEN_REPORTS = ("open", "reviewing")
_FOOD_NOTICES = ("food_hold", "food_warning")


# --- Overview -----------------------------------------------------------------
def overview(db: Session) -> dict[str, Any]:
    now = clock.utcnow()
    today = clock.end_of_day(clock.today() - timedelta(days=1))
    week = now - timedelta(days=7)

    def count(model: Any, *conditions: Any) -> Any:
        return select(func.count()).select_from(model).where(*conditions).scalar_subquery()

    completed = Claim.state == "completed"
    totals = db.execute(
        select(
            count(Claim, Claim.state.in_(LIVE_STATES)).label("claims_open"),
            count(Claim, Claim.state == "awaiting_giver").label("awaiting_now"),
            count(Claim, completed, Claim.completed_at >= today).label("completed_today"),
            count(
                Claim,
                completed,
                Claim.method == "attest",
                Claim.confirmed_at.is_(None),
                Claim.disputed_at.is_(None),
            ).label("attest_unconfirmed"),
            count(
                Report, Report.kind == "disputed_handover", Report.status.in_(_OPEN_REPORTS)
            ).label("disputes_open"),
            count(Report, Report.status == "open").label("reports_open"),
            count(Listing, Listing.status == "frozen").label("listings_frozen"),
            count(Verification, Verification.state == "pending").label("verifications_pending"),
            count(Job, Job.dead_at.is_not(None)).label("jobs_dead"),
            select(func.max(WorkerBeat.seen_at)).scalar_subquery().label("worker_last_seen"),
        )
    ).one()
    active = _by(
        db,
        select(Listing.governorate, func.count())
        .where(Listing.status == "active", Listing.pickup_end > now)
        .group_by(Listing.governorate),
    )
    recent = db.execute(
        select(Listing.governorate, Claim.method, func.count())
        .join(Listing, Listing.id == Claim.listing_id)
        .where(completed, Claim.completed_at >= week)
        .group_by(Listing.governorate, Claim.method)
    ).all()
    return {
        **totals._asdict(),
        "listings_active": sum(active.values()),
        "completed_7d": sum(row[2] for row in recent),
        "by_method": {name: sum(row[2] for row in recent if row[1] == name) for name in METHODS},
        "by_governorate": [
            {
                "code": code,
                "active": active.get(code, 0),
                "completed_7d": sum(row[2] for row in recent if row[0] == code),
            }
            for code in GOVERNORATES
        ],
    }


def _by(db: Session, query: Any) -> dict[str, int]:
    return {row[0]: row[1] for row in db.execute(query)}


# --- Finding things -----------------------------------------------------------
_FULL_NAME = func.ar_tokens(User.first_name + " " + User.last_name)
_ALIAS = func.ar_tokens(User.alias)
_SHOP_NAME = func.ar_tokens(Provider.name)


def _user_is(q: str) -> ColumnElement[bool]:
    """People by any part of their name or alias, by phone or by e-mail."""
    if phone := normalize_phone(q):
        return User.phone == phone
    if "@" in q:
        return User.email_key == email_key(q)
    return or_(matches(_FULL_NAME, q), User.alias.is_not(None) & matches(_ALIAS, q))


def _uuid(text: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(text.strip())
    except ValueError:
        return None


def search(db: Session, admin: User, q: str) -> dict[str, Any]:
    key = _uuid(q)
    record = ascii_digits(q).strip().upper()
    found: list[dict[str, Any]] = []

    def add(kind: str, row_id: uuid.UUID, title: str, subtitle: str) -> None:
        found.append({"type": kind, "id": row_id, "title": title, "subtitle": subtitle})

    for claim, listing, person in db.execute(
        select(Claim, Listing, User)
        .join(Listing, Listing.id == Claim.listing_id)
        .join(User, User.id == Claim.claimant_id)
        .where(Claim.id == key if key else Claim.record_no == record)
        .limit(MAX_HITS)
    ):
        add("claim", claim.id, claim.record_no, f"{listing.title} · {_name(person)}")
    for person in db.scalars(
        select(User)
        .where(User.id == key if key else _user_is(q), User.verified_at.is_not(None))
        .order_by(User.id.desc())
        .limit(MAX_HITS)
    ):
        add("user", person.id, _name(person), person.phone or person.email or "")
    for provider in db.scalars(
        select(Provider)
        .where(Provider.id == key if key else matches(_SHOP_NAME, q))
        .order_by(Provider.id.desc())
        .limit(MAX_HITS)
    ):
        add("provider", provider.id, provider.name or provider.kind, provider.area_ar)
    for listing in db.scalars(
        select(Listing)
        .where(
            Listing.id == key if key else matches(Listing.search, q),
            # The index covers live offers; the others are reached by their id.
            *([] if key else [Listing.status == "active"]),
        )
        .order_by(Listing.id.desc())
        .limit(MAX_HITS)
    ):
        add("listing", listing.id, listing.title, listing.provider_name or listing.area_ar)
    audit(db, admin, "search", "all", key, note=q[:200])
    db.commit()
    return {"hits": found[:MAX_HITS]}


def _name(person: User) -> str:
    """The real name, and what everybody else sees instead of it."""
    name = f"{person.first_name} {person.last_name}".strip()
    return f"{name} ({person.alias})" if person.alias else name


def _newest(
    db: Session, model: Any, conditions: list[Any], limit: int, cursor: str | None
) -> dict[str, Any]:
    after = decode_cursor(cursor, uuid.UUID)
    if after:
        conditions.append(model.id < after[0])
    rows = db.scalars(select(model).where(*conditions).order_by(model.id.desc()).limit(limit + 1))
    return page(list(rows), limit, lambda row: encode_cursor(row.id))


# --- Lists --------------------------------------------------------------------
def find_users(
    db: Session,
    admin: User,
    q: str | None,
    governorate: str | None,
    suspended: bool | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    conditions: list[Any] = [User.verified_at.is_not(None), User.deleted_at.is_(None)]
    if q:
        conditions.append(_user_is(q))
    if governorate:
        conditions.append(User.governorate == governorate)
    if suspended is not None:
        conditions.append(
            User.suspended_at.is_not(None) if suspended else User.suspended_at.is_(None)
        )
    result = _newest(db, User, conditions, limit, cursor)
    result["items"] = [reports.admin_user(row) for row in result["items"]]
    audit(db, admin, "users_read", "user", note=q)
    db.commit()
    return result


def find_providers(
    db: Session,
    admin: User,
    q: str | None,
    governorate: str | None,
    suspended: bool | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    """Businesses. A household is part of its person and found there."""
    conditions: list[Any] = [Provider.kind != INDIVIDUAL]
    if q:
        conditions.append(matches(_SHOP_NAME, q))
    if governorate:
        conditions.append(Provider.governorate == governorate)
    if suspended is not None:
        conditions.append(
            Provider.suspended_at.is_not(None) if suspended else Provider.suspended_at.is_(None)
        )
    result = _newest(db, Provider, conditions, limit, cursor)
    result["items"] = [provider_row(db, row, admin) for row in result["items"]]
    return result


def provider_detail(db: Session, admin: User, provider_id: uuid.UUID) -> dict[str, Any]:
    """The same row for one provider, households included: traces lead to them."""
    result = provider_row(db, providers.get(db, provider_id), admin)
    audit(db, admin, "provider_read", "provider", provider_id)
    db.commit()
    return result


def provider_row(db: Session, provider: Provider, admin: User) -> dict[str, Any]:
    return {
        **providers.describe(db, provider, admin),
        "phone": provider.phone,
        "status": "suspended" if provider.suspended_at else "active",
        "owner_id": provider.owner_id,
    }


def find_listings(
    db: Session,
    q: str | None,
    governorate: str | None,
    status: str | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    conditions: list[Any] = []
    if q:
        conditions.append(matches(Listing.search, q))
    if governorate:
        conditions.append(Listing.governorate == governorate)
    if status:
        conditions.append(_has_status(status))
    after = decode_cursor(cursor, uuid.UUID)
    if after:
        conditions.append(Listing.id < after[0])
    query = listings.owner_rows(*conditions).order_by(Listing.id.desc()).limit(limit + 1)
    result = page(list(db.execute(query).all()), limit, lambda row: encode_cursor(row.id))
    result["items"] = listings.owner_cards(db, result["items"])
    return result


def _has_status(status: str) -> ColumnElement[bool]:
    """As people see it: over when the window closed, even if no job ran since."""
    now = clock.utcnow()
    open_ones = ("active", "reserved", "sold_out")
    if status == "expired":
        return or_(
            Listing.status == "expired", Listing.status.in_(open_ones) & (Listing.pickup_end <= now)
        )
    if status in open_ones:
        return (Listing.status == status) & (Listing.pickup_end > now)
    return Listing.status == status


# --- One person ---------------------------------------------------------------
def _person(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AppError("NOT_FOUND")
    return user


def user_detail(db: Session, admin: User, user_id: uuid.UUID) -> dict[str, Any]:
    user = _person(db, user_id)

    def count(model: Any, *conditions: Any) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0

    rows = db.execute(
        select(Provider.id, Provider.name, Provider.kind, ProviderMember.role)
        .join(ProviderMember, ProviderMember.provider_id == Provider.id)
        .where(ProviderMember.user_id == user.id)
        .order_by(Provider.id)
    ).all()
    result = {
        **reports.admin_user(user),
        "providers": [row._asdict() for row in rows],
        "no_shows_30d": lifecycle.no_shows(db, user.id),
        "completed_pickups": accounts.completed_pickups(db, user.id),
        "completed_handovers": count(Claim, Claim.handed_by == user.id, Claim.state == "completed"),
        "reports_against": count(Report, Report.against_id == user.id),
        "reports_by": count(Report, Report.reporter_id == user.id),
    }
    audit(db, admin, "user_read", "user", user.id)
    db.commit()
    return result


# --- Suspending ---------------------------------------------------------------
def suspend_user(
    db: Session, admin: User, user_id: uuid.UUID, on: bool, reason: str
) -> dict[str, Any]:
    """The person is out at once: sessions end, their claims and home offers stop.

    A business they own goes on without them; it has a switch of its own.
    """
    user = _person(db, user_id)
    if user.id == admin.id:
        raise AppError("FORBIDDEN", "Nobody can suspend themselves")
    # First the lock-out, so that nothing new appears while the rest is cleaned up. Asking
    # again finishes the job if this process dies half way.
    user.suspended_at = (user.suspended_at or clock.utcnow()) if on else None
    accounts.revoke_sessions(db, user.id)
    audit(db, admin, "user_suspend" if on else "user_restore", "user", user.id, reason)
    home = db.scalars(select(Provider).filter_by(owner_id=user.id, kind=INDIVIDUAL)).first()
    if home:
        home.suspended_at = user.suspended_at
    db.commit()
    if on:
        waits.forget(db, user.id)
        db.commit()
        for claim_id in db.scalars(
            select(Claim.id).where(
                Claim.claimant_id == user.id,
                Claim.state.in_(LIVE_STATES),
                Claim.sent_at.is_(None),  # a company has it: it arrives or comes back
            )
        ).all():
            _cancel(db, admin, claim_id)
    if home:
        _switch_offers(db, admin, home, off=on)
    return reports.admin_user(user)


def _cancel(db: Session, admin: User, claim_id: uuid.UUID) -> None:
    listing, claim = lifecycle.locked_claim(db, claim_id)
    if claim.state in LIVE_STATES:
        givers = member_ids(db, listing.provider_id)
        lifecycle.cancel(db, listing, claim, "admin_cancelled", actor=admin, tell=givers)
        lifecycle.next_in_line(db, listing)
    db.commit()


def suspend_provider(
    db: Session, admin: User, provider_id: uuid.UUID, on: bool, reason: str
) -> dict[str, Any]:
    provider = providers.get(db, provider_id)
    provider.suspended_at = (provider.suspended_at or clock.utcnow()) if on else None
    action = "provider_suspend" if on else "provider_restore"
    audit(db, admin, action, "provider", provider.id, reason)
    db.commit()
    _switch_offers(db, admin, provider, off=on)
    return provider_row(db, provider, admin)


def _switch_offers(db: Session, admin: User, provider: Provider, *, off: bool) -> None:
    """Hide every open offer and end its claims, or show again what a suspension hid."""
    wanted: ColumnElement[bool] = Listing.status.not_in(
        ("withdrawn", "expired", "hidden", "frozen")
    )
    if not off:
        wanted = Listing.status == "hidden"
    for listing_id in db.scalars(
        select(Listing.id).where(Listing.provider_id == provider.id, wanted).order_by(Listing.id)
    ).all():
        listing = lifecycle.locked(db, listing_id)
        if off:
            listing.status = "hidden"
            lifecycle.cancel_live(db, listing, "admin_cancelled", actor=admin)
        elif listing.status == "hidden" and not _hidden_on_purpose(db, listing_id):
            lifecycle.resume(listing)
        db.commit()


def _hidden_on_purpose(db: Session, listing_id: uuid.UUID) -> bool:
    """Hidden by an administrator's own decision, which outlives a suspension."""
    last = db.scalar(
        select(AuditRow.action)
        .where(
            AuditRow.target_type == "listing",
            AuditRow.target_id == listing_id,
            AuditRow.action.in_(("listing_hide", "listing_unhide")),
        )
        .order_by(AuditRow.id.desc())
        .limit(1)
    )
    return last == "listing_hide"


# --- One listing --------------------------------------------------------------
def _hide(db: Session, listing: Listing, admin: User, reason: str) -> None:
    if listing.status == "withdrawn":
        raise AppError("INVALID_STATE", state=listing.status)
    listing.status = "hidden"


def _unhide(db: Session, listing: Listing, admin: User, reason: str) -> None:
    if db.get_one(Provider, listing.provider_id).suspended_at:
        raise AppError("INVALID_STATE", "Its provider is suspended", state=listing.status)
    if listing.status == "hidden":
        lifecycle.resume(listing)


_ACTIONS: dict[str, Callable[[Session, Listing, User, str], None]] = {
    "freeze": lifecycle.freeze,
    "unfreeze": lifecycle.unfreeze,
    "hide": _hide,
    "unhide": _unhide,
}


def moderate(
    db: Session, admin: User, listing_id: uuid.UUID, action: str, reason: str
) -> dict[str, Any]:
    listing = lifecycle.locked(db, listing_id)
    _ACTIONS[action](db, listing, admin, reason)
    audit(db, admin, f"listing_{action}", "listing", listing.id, reason)
    db.commit()
    return listings.detail(db, listing, admin)


def notify_takers(db: Session, admin: User, listing_id: uuid.UUID, data: NotifyTakersIn) -> int:
    """Everybody who collected lately, and everybody who was told to wait."""
    listing = lifecycle.locked(db, listing_id)
    people = set(lifecycle.recent_takers(db, listing))
    people.update(
        db.scalars(
            select(Notice.user_id).where(
                Notice.type.in_(_FOOD_NOTICES),
                Notice.data["listing_id"].astext == str(listing.id),
                Notice.user_id.in_(
                    select(Claim.claimant_id).where(
                        Claim.listing_id == listing.id, Claim.state == "completed"
                    )
                ),
            )
        )
    )
    notify(
        db,
        sorted(people),
        data.kind,
        listing_id=listing.id,
        title=listing.title,
        note_ar=data.note_ar or None,
        note_en=data.note_en or None,
    )
    custody.record(db, listing, "takers_notified", actor=admin, kind=data.kind, people=len(people))
    if data.kind == "food_clear":
        lifecycle.unfreeze(db, listing, admin, "food_clear")
    note = " / ".join(filter(None, (data.note_ar, data.note_en))) or None
    audit(db, admin, data.kind, "listing", listing.id, note)
    db.commit()
    return len(people)


def settle_report(
    db: Session, admin: User, report_id: uuid.UUID, status: str, admin_note: str | None
) -> dict[str, Any]:
    report = reports.settle(db, report_id, status, admin_note)
    audit(db, admin, f"report_{status}", "report", report.id, admin_note)
    db.commit()
    return reports.describe(db, [report])[0]


# --- Machinery ----------------------------------------------------------------
def jobs(db: Session, state: str) -> list[Job]:
    query = select(Job).limit(200)
    if state == "dead":
        query = query.where(Job.dead_at.is_not(None)).order_by(Job.dead_at.desc())
    else:
        query = query.where(Job.dead_at.is_(None)).order_by(Job.run_at)
    return list(db.scalars(query))


def retry_job(db: Session, admin: User, job_id: int) -> None:
    done = db.execute(
        update(Job)
        .where(Job.id == job_id)
        .values(dead_at=None, attempts=0, run_at=clock.utcnow())
        .returning(Job.id)
    ).first()
    if done is None:
        raise AppError("NOT_FOUND")
    audit(db, admin, "job_retry", "job", note=str(job_id))
    db.commit()


def audit_log(db: Session, limit: int, cursor: str | None) -> dict[str, Any]:
    result = _newest(db, AuditRow, [], limit, cursor)
    shown = ("id", "admin_name", "action", "target_type", "target_id", "note", "created_at")
    result["items"] = [{name: getattr(row, name) for name in shown} for row in result["items"]]
    return result
