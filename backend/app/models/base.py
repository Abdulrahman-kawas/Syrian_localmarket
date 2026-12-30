"""Column helpers shared by the tables."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from sqlalchemy import CheckConstraint, DateTime, Uuid
from sqlalchemy.orm import mapped_column

from app.core import clock
from app.core.ids import uuid7
from app.db.base import Base
from app.reference import values

Id = Annotated[uuid.UUID, mapped_column(Uuid, primary_key=True, default=uuid7)]
At = Annotated[datetime, mapped_column(DateTime(timezone=True))]
CreatedAt = Annotated[
    datetime, mapped_column(DateTime(timezone=True), default=lambda: clock.utcnow())
]


def one_of(column: str, kind: object) -> CheckConstraint:
    """``column`` holds one member of a list of app.reference (or null)."""
    allowed = ", ".join(f"'{value}'" for value in values(kind))
    return CheckConstraint(f"{column} IN ({allowed})", name=column)


__all__ = ["At", "Base", "CreatedAt", "Id", "one_of"]
