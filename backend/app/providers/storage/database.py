"""Pictures as rows in PostgreSQL, for trials and very small installs.

For a host whose disk is wiped at every restart and that has no picture store. Every
picture then goes through the API and the database and is part of every backup, about
200 KB each, so it is not for an app that many people use.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal
from app.models import MediaFile
from app.providers.base import ProviderError


class DatabaseStorage:
    def __init__(self, public_base_url: str = "") -> None:
        self.public_base = public_base_url.rstrip("/") or None

    def save(self, data: bytes, key: str, content_type: str) -> None:
        row = insert(MediaFile).values(name=key, content_type=content_type, data=data)
        try:
            with SessionLocal.begin() as db:
                db.execute(row.on_conflict_do_nothing())
        except SQLAlchemyError as exc:
            raise ProviderError(f"database storage failed: {type(exc).__name__}") from exc


def read(name: str) -> tuple[bytes, str] | None:
    with SessionLocal() as db:
        row = db.execute(
            select(MediaFile.data, MediaFile.content_type).where(MediaFile.name == name)
        ).first()
    return (row.data, row.content_type) if row else None
