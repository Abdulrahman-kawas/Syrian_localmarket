"""Database engine and session management."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from anyio import CancelScope, CapacityLimiter, to_thread
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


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
        pool_timeout=5,
        hide_parameters=True,  # error logs must not repeat addresses or phone numbers
        connect_args=connect_args(settings.db_statement_timeout_ms),
    )


engine = _build_engine()

# Rows stay readable after a commit; whoever is about to change one locks and reloads it.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


async def get_db() -> AsyncGenerator[Session]:
    """FastAPI dependency that yields a scoped session and always closes it.

    Making a session asks nobody anything, so that needs no thread. Closing one that is
    still in use does: a thread beside the usual ones, because those may all be waiting for
    the connection that is given back here, and also when the caller has gone away.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        if db.in_transaction():
            with CancelScope(shield=True):
                await to_thread.run_sync(db.close, limiter=CapacityLimiter(1))
        else:
            db.close()
