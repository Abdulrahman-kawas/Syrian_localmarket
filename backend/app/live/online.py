"""Who has Lamma open right now, for the person they are talking with. Only now: no record
of when somebody was here, and nothing of it is kept."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.models import AuthSession, Online, User

# A server writes its people down anew three times in this time. One that died is forgotten.
LASTS = timedelta(seconds=90)


def write(
    db: Session, server: uuid.UUID, came: Collection[str], went: Collection[str], *, all_: bool
) -> list[str]:
    """Note who came and who went. Returns who is nowhere any more."""
    until = clock.utcnow() + LASTS
    if came:
        # Always in the same order, so that two servers never wait for each other.
        rows = [{"server": server, "user_id": person, "until": until} for person in sorted(came)]
        new = insert(Online).values(rows)
        db.execute(
            new.on_conflict_do_update(
                index_elements=[Online.user_id, Online.server], set_={"until": new.excluded.until}
            )
        )
    gone = set(went)
    if went:
        db.execute(delete(Online).where(Online.server == server, Online.user_id.in_(went)))
    if all_:
        db.execute(update(Online).where(Online.server == server).values(until=until))
        lost = delete(Online).where(Online.until <= clock.utcnow()).returning(Online.user_id)
        gone |= {str(person) for person in db.scalars(lost)}
    elsewhere = among(db, gone) if gone else set()
    db.commit()
    return sorted(gone - elsewhere)


def among(db: Session, people: Collection[str]) -> set[str]:
    """Which of them are here."""
    found = db.scalars(
        select(Online.user_id)
        .where(Online.user_id.in_(people), Online.until > clock.utcnow())
        .distinct()
    )
    return {str(person) for person in found}


def leave(db: Session, server: uuid.UUID) -> None:
    """This server stops. Its people come back to another one in a moment."""
    db.execute(delete(Online).where(Online.server == server))
    db.commit()


def still_in(db: Session, sessions: Collection[uuid.UUID]) -> set[uuid.UUID]:
    """Which of these sign-ins are still good."""
    return set(
        db.scalars(
            select(AuthSession.id)
            .join(User, User.id == AuthSession.user_id)
            .where(
                AuthSession.id.in_(sessions),
                AuthSession.revoked_at.is_(None),
                User.suspended_at.is_(None),
                User.deleted_at.is_(None),
            )
        )
    )
