"""Pictures: storing an upload and describing stored ones."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import invalid
from app.core.middleware import request_base
from app.media.upload import StoredImage, file_name
from app.models import Media, User
from app.providers.storage import storage
from app.providers.storage.local import URL_PREFIX


def describe(media: Any) -> dict[str, Any]:
    base = storage().public_base or f"{request_base.get()}{URL_PREFIX}"
    return {
        "id": media.id,
        "w240": f"{base}/{file_name(media.id, 240)}",
        "w640": f"{base}/{file_name(media.id, 640)}",
        "w1280": f"{base}/{file_name(media.id, 1280)}",
        "width": media.width,
        "height": media.height,
        "color": media.color,
    }


def add(db: Session, owner: User, media_id: uuid.UUID, stored: StoredImage) -> dict[str, Any]:
    media = Media(
        id=media_id,
        owner_id=owner.id,
        width=stored.width,
        height=stored.height,
        color=stored.color,
    )
    db.add(media)
    db.commit()
    return describe(media)


def by_id(db: Session, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
    wanted = set(ids)
    if not wanted:
        return {}
    rows = db.execute(
        select(Media.id, Media.width, Media.height, Media.color).where(Media.id.in_(wanted))
    )
    return {row.id: describe(row) for row in rows}


def check_usable(
    db: Session,
    user: User,
    ids: list[uuid.UUID],
    field: str = "media_ids",
    already: Iterable[uuid.UUID] = (),
) -> list[uuid.UUID]:
    """Only pictures this person uploaded, or that are in place already, may be attached."""
    unique = list(dict.fromkeys(ids))
    fresh = set(unique) - set(already)
    if fresh:
        mine = set(
            db.scalars(select(Media.id).where(Media.id.in_(fresh), Media.owner_id == user.id))
        )
        if mine != fresh:
            raise invalid(field, "unknown picture")
    return unique
