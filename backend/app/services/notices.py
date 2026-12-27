"""The in-app inbox, and the push that points to it."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.ids import uuid7
from app.models import Job, Notice, ProviderMember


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


def member_ids(db: Session, provider_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        db.scalars(select(ProviderMember.user_id).where(ProviderMember.provider_id == provider_id))
    )
