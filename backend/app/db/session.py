"""Database engine and session management."""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from anyio import CancelScope, CapacityLimiter, fail_after, to_thread
from anyio.lowlevel import RunVar
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.errors import AppError

# Longer than this nobody waits for a turn: a quick "try again" is better than a page that
# hangs, and it lets a busy server catch up.
WAIT_S = 5


def connect_args(statement_timeout_ms: int) -> dict[str, Any]:
    """Per-connection server settings.

    JIT compilation costs more than it saves on this app's short queries. A pooler in
    transaction mode rejects start-up options; set them on the database role instead
    (``ALTER ROLE ... SET jit = off``) when DB_PGBOUNCER is true.
    """
    args: dict[str, Any] = {"connect_timeout": 5}
    if not settings.db_pgbouncer:
        args["options"] = f"-c jit=off -c timezone=UTC -c statement_timeout={statement_timeout_ms}"
    return args


def _build_engine() -> Engine:
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,  # managed Postgres drops idle connections
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=WAIT_S,
        hide_parameters=True,  # error logs must not repeat addresses or phone numbers
        connect_args=connect_args(settings.db_statement_timeout_ms),
    )


engine = _build_engine()

# Rows stay readable after a commit; whoever is about to change one locks and reloads it.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


# A request takes its connection in one thread, for who is asking, and goes on in another. If
# more came in than there are connections, the ones without would fill all threads, waiting,
# and the ones with a connection would get no thread to finish: everybody would wait for
# everybody. So no more come in than can be served, and the others queue here, where waiting
# costs neither a thread nor a connection. Two connections are left for the health check and
# for pictures kept in the database.
_ROOM: RunVar[CapacityLimiter] = RunVar("requests with a database session")


def _room() -> CapacityLimiter:
    try:
        return _ROOM.get()
    except LookupError:
        room = CapacityLimiter(max(1, settings.db_pool_size + settings.db_max_overflow - 2))
        _ROOM.set(room)
        return room


async def _come_in(db: Session) -> None:
    try:
        with fail_after(WAIT_S):
            await _room().acquire_on_behalf_of(db)
    except TimeoutError:
        raise AppError("SERVICE_UNAVAILABLE", headers={"Retry-After": "3"}) from None
    db.info["inside"] = True


def leave(db: Session) -> None:
    """The request needs the database no more, or not for a while: somebody else may come in."""
    if db.info.pop("inside", False):
        _room().release_on_behalf_of(db)


@asynccontextmanager
async def outside(db: Session) -> AsyncIterator[None]:
    """For long work that asks the database nothing, after a commit: others come in meanwhile."""
    leave(db)
    yield
    await _come_in(db)


async def get_db() -> AsyncGenerator[Session]:
    """FastAPI dependency that yields a scoped session and always closes it.

    Making a session asks nobody anything, so that needs no thread. Closing one that is
    still in use does: a thread beside the usual ones, because those may all be waiting for
    the connection that is given back here, and also when the caller has gone away.
    """
    db = SessionLocal()
    await _come_in(db)
    try:
        yield db
    finally:
        try:
            if db.in_transaction():
                with CancelScope(shield=True):
                    await to_thread.run_sync(db.close, limiter=CapacityLimiter(1))
            else:
                db.close()
        finally:
            leave(db)
