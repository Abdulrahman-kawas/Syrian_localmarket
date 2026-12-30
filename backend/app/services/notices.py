"""The in-app inbox, and the push that points to it."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.ids import uuid7
from app.core.pages import decode_cursor, encode_cursor, page
from app.models import Job, Notice, ProviderMember, User


def enqueue(db: Session, kind: str, payload: dict[str, Any]) -> None:
    """Hand work to app.worker; it runs after this transaction commits."""
    now = clock.utcnow()
    db.execute(insert(Job).values(kind=kind, payload=payload, run_at=now, created_at=now))


def notify(db: Session, user_ids: Iterable[uuid.UUID], kind: str, **data: object) -> None:
    """Tell people something. ``data`` holds only the keys the contract lists."""
    now = clock.utcnow()
    clean = {
        key: str(value) if isinstance(value, uuid.UUID) else value
        for key, value in data.items()
        if value is not None
    }
    rows = [
        {"id": uuid7(), "user_id": user_id, "type": kind, "data": clean, "created_at": now}
        for user_id in dict.fromkeys(user_ids)
    ]
    if not rows:
        return
    db.flush()
    db.execute(insert(Notice), rows)
    if settings.push_provider != "none":
        enqueue(db, "push", {"notice_ids": [str(row["id"]) for row in rows]})


# --- The inbox ----------------------------------------------------------------
def search(db: Session, user: User, limit: int, cursor: str | None) -> dict[str, Any]:
    query = (
        select(Notice).where(Notice.user_id == user.id).order_by(Notice.id.desc()).limit(limit + 1)
    )
    before = decode_cursor(cursor, uuid.UUID)
    if before:
        query = query.where(Notice.id < before[0])
    result = page(list(db.scalars(query).all()), limit, lambda row: encode_cursor(row.id))
    result["items"] = [
        {
            "id": row.id,
            "type": row.type,
            "data": row.data,
            "read": row.read_at is not None,
            "created_at": row.created_at,
        }
        for row in result["items"]
    ]
    return result


def mark_read(db: Session, user: User, up_to_id: uuid.UUID) -> None:
    db.execute(
        update(Notice)
        .where(Notice.user_id == user.id, Notice.read_at.is_(None), Notice.id <= up_to_id)
        .values(read_at=clock.utcnow())
    )
    db.commit()


def member_ids(db: Session, provider_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        db.scalars(select(ProviderMember.user_id).where(ProviderMember.provider_id == provider_id))
    )
