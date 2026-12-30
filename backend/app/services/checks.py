"""Asking to be verified, and what administrators decide (contract 14.3)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, invalid
from app.core.pages import decode_cursor, encode_cursor, page
from app.models import Provider, User, Verification
from app.reference import INDIVIDUAL
from app.schemas.verification import VerificationIn
from app.services import media, providers, streets, verification
from app.services.admin import provider_row
from app.services.audit import audit
from app.services.notices import member_ids, notify
from app.services.reports import admin_user


# --- Asking -------------------------------------------------------------------
def submit(db: Session, user: User, data: VerificationIn) -> dict[str, Any]:
    pictures = list(dict.fromkeys(data.media_ids))
    if data.provider_id:
        provider = providers.get(db, data.provider_id)
        providers.require_member(db, provider.id, user, owner=True)
        if provider.kind == INDIVIDUAL:
            raise invalid("provider_id", "a home is verified as its person: leave this out")
        if provider.checked_at:
            raise AppError("INVALID_STATE", "Already verified", state="verified")
        if provider.phone is None:
            raise invalid("phone", "add the phone number of the business first")
        if not pictures:
            raise invalid("media_ids", "one picture of the front or the sign is needed")
        media.check_usable(db, user, pictures)
    else:
        if user.checked_at:
            raise AppError("INVALID_STATE", "Already verified", state="verified")
        if pictures:
            raise invalid("media_ids", "no pictures of people or their papers")
        if data.register_no:
            raise invalid("register_no", "only a business has one")
    request = Verification(
        user_id=user.id,
        provider_id=data.provider_id,
        register_no=data.register_no or None,
        note=data.note or None,
        media_ids=pictures,
        state="pending",
    )
    db.add(request)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError("ALREADY_PENDING") from None
    return describe(request)


def describe(row: Verification) -> dict[str, Any]:
    return {
        "id": row.id,
        "provider_id": row.provider_id,
        "state": row.state,
        "reason": row.reason,
        "submitted_at": row.submitted_at,
        "decided_at": row.decided_at,
    }


def mine(db: Session, user: User) -> list[dict[str, Any]]:
    owned = select(Provider.id).where(Provider.owner_id == user.id)
    rows = db.scalars(
        select(Verification)
        .where(
            or_(
                Verification.provider_id.in_(owned),
                (Verification.user_id == user.id) & Verification.provider_id.is_(None),
            )
        )
        .order_by(Verification.id.desc())
        .limit(50)
    )
    return [describe(row) for row in rows]


# --- Deciding -----------------------------------------------------------------
def search(db: Session, admin: User, state: str, limit: int, cursor: str | None) -> dict[str, Any]:
    """Whoever waits longest comes first; of the decided ones, the newest."""
    query = select(Verification).where(Verification.state == state)
    waiting = state == "pending"
    after = decode_cursor(cursor, uuid.UUID)
    if after:
        query = query.where(Verification.id > after[0] if waiting else Verification.id < after[0])
    query = query.order_by(Verification.id if waiting else Verification.id.desc())
    rows = db.scalars(query.limit(limit + 1)).all()
    result = page(list(rows), limit, lambda row: encode_cursor(row.id))
    result["items"] = [for_admin(db, row, admin) for row in result["items"]]
    return result


def for_admin(db: Session, row: Verification, admin: User) -> dict[str, Any]:
    images = media.by_id(db, row.media_ids)
    provider = db.get(Provider, row.provider_id) if row.provider_id else None
    return {
        **describe(row),
        "provider": provider_row(db, provider, admin) if provider else None,
        "user": admin_user(db.get_one(User, row.user_id)),
        "register_no": row.register_no,
        "note": row.note,
        "images": [images[i] for i in row.media_ids if i in images],
        "move": row.move,
    }


def decide(
    db: Session, admin: User, request_id: uuid.UUID, approve: bool, reason: str | None
) -> dict[str, Any]:
    if not approve and not reason:
        raise invalid("reason", "tell them what is missing")
    about = db.get(Verification, request_id)
    if about is None:
        raise AppError("NOT_FOUND")
    provider = db.get(Provider, about.provider_id) if about.provider_id else None
    user = db.get_one(User, about.user_id)
    now = clock.utcnow()
    if approve:
        if provider:
            verification.mark_business(db, provider, now)
        else:
            verification.mark_person(db, user, now)
    # Offers and the provider are locked by now; the request comes last.
    db.refresh(about, with_for_update=True)
    if about.state != "pending":
        state = about.state
        db.rollback()
        raise AppError("INVALID_STATE", state=state)
    about.state = "verified" if approve else "rejected"
    about.reason = reason or None
    about.decided_at, about.decided_by = now, admin.id
    if provider and approve:
        if about.move:
            providers.settle(db, provider, about.move)
        about.lat, about.lng = provider.lat, provider.lng
        streets.learn(db, provider)
    notify(
        db,
        member_ids(db, provider.id) if provider else [user.id],
        "verification_result",
        provider_id=provider.id if provider else None,
        name=provider.name if provider else None,
        state=about.state,
        reason=about.reason,
        **({"move": True} if about.move else {}),
    )
    what = "verification_approve" if approve else "verification_refuse"
    kind, target = ("provider", provider.id) if provider else ("user", user.id)
    audit(db, admin, what, kind, target, reason)
    db.commit()
    if provider and approve:
        verification.catch_up(db, provider)
    return for_admin(db, about, admin)


def unverify_provider(
    db: Session, admin: User, provider_id: uuid.UUID, reason: str
) -> dict[str, Any]:
    provider = providers.get(db, provider_id)
    if provider.kind == INDIVIDUAL:
        raise invalid("provider_id", "a home is verified as its person")
    if provider.checked_at:
        verification.mark_business(db, provider, None)
        _tell_mark_is_gone(db, member_ids(db, provider.id), provider, reason)
    audit(db, admin, "provider_unverify", "provider", provider.id, reason)
    db.commit()
    verification.catch_up(db, provider)
    return provider_row(db, provider, admin)


def unverify_user(db: Session, admin: User, user_id: uuid.UUID, reason: str) -> dict[str, Any]:
    user = db.get(User, user_id)
    if user is None:
        raise AppError("NOT_FOUND")
    if user.checked_at:
        verification.mark_person(db, user, None)
        _tell_mark_is_gone(db, [user.id], None, reason)
    audit(db, admin, "user_unverify", "user", user.id, reason)
    db.commit()
    return admin_user(user)


def _tell_mark_is_gone(
    db: Session, people: list[uuid.UUID], provider: Provider | None, reason: str
) -> None:
    notify(
        db,
        people,
        "verification_result",
        provider_id=provider.id if provider else None,
        name=provider.name if provider else None,
        state="rejected",
        reason=reason,
    )
