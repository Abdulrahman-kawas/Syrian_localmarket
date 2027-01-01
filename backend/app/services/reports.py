"""Reports as administrators see and settle them."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError
from app.core.pages import decode_cursor, encode_cursor, page
from app.models import Claim, Listing, Report, User
from app.services import lifecycle, media, trust


def admin_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "alias": user.alias,
        "verified": user.checked_at is not None,
        "phone": user.phone,
        "phone_verified": user.phone_verified_at is not None,
        "email": user.email,
        "governorate": user.governorate,
        "role": user.role,
        "suspended": user.suspended_at is not None,
        "created_at": user.created_at,
    }


def _pairs(db: Session, query: Select[uuid.UUID, str]) -> dict[uuid.UUID, str]:
    return {row[0]: row[1] for row in db.execute(query)}


def describe(db: Session, rows: Sequence[Report]) -> list[dict[str, Any]]:
    reporters = {
        user.id: user
        for user in db.scalars(
            select(User).where(User.id.in_({r.reporter_id for r in rows if r.reporter_id}))
        )
    }
    records = _pairs(
        db,
        select(Claim.id, Claim.record_no).where(
            Claim.id.in_({r.claim_id for r in rows if r.claim_id})
        ),
    )
    titles = _pairs(
        db,
        select(Listing.id, Listing.title).where(
            Listing.id.in_({r.listing_id for r in rows if r.listing_id})
        ),
    )
    images = media.by_id(db, (i for r in rows for i in r.media_ids))
    return [
        {
            "id": row.id,
            "kind": row.kind,
            "status": row.status,
            "note": row.note,
            "contact": row.contact,
            "images": [images[i] for i in row.media_ids if i in images],
            "reporter": admin_user(reporters[row.reporter_id]) if row.reporter_id else None,
            "claim_id": row.claim_id,
            "record_no": records.get(row.claim_id) if row.claim_id else None,
            "listing_id": row.listing_id,
            "listing_title": titles.get(row.listing_id) if row.listing_id else None,
            "admin_note": row.admin_note,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }
        for row in rows
    ]


def search(
    db: Session, status: str | None, kind: str | None, limit: int, cursor: str | None
) -> dict[str, Any]:
    query = select(Report).order_by(Report.id.desc()).limit(limit + 1)
    if status:
        query = query.where(Report.status == status)
    if kind:
        query = query.where(Report.kind == kind)
    after = decode_cursor(cursor, uuid.UUID)
    if after:
        query = query.where(Report.id < after[0])
    result = page(list(db.scalars(query).all()), limit, lambda row: encode_cursor(row.id))
    result["items"] = describe(db, result["items"])
    return result


def write(
    db: Session, user: User | None, kind: str, note: str, contact: str | None
) -> dict[str, Any]:
    """A complaint or an idea about the service itself, also from somebody without an account."""
    report = lifecycle.open_report(db, kind, reporter=user, note=note)
    report.contact = contact or None
    db.commit()
    return {"id": report.id}


def settle(db: Session, report_id: uuid.UUID, status: str, admin_note: str | None) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise AppError("NOT_FOUND")
    claim = None
    if report.kind == "disputed_handover" and report.claim_id:
        _, claim = lifecycle.locked_claim(db, report.claim_id)
    db.refresh(report, with_for_update=True)
    report.status = status
    if admin_note is not None:
        report.admin_note = admin_note or None
    report.updated_at = clock.utcnow()
    if claim and status == "dismissed":  # the handover did happen
        trust.count(db, claim)
    elif claim:
        trust.discount(db, claim)
    trust.review(db, report)
    return report
