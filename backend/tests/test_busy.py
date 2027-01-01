"""More people than connections: a short queue, then a plain "try again", never a deadlock."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import anyio
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import TimeoutError as PoolTimeout

from app.core.config import settings
from app.core.errors import AppError, register_error_handlers
from app.db import session
from app.db.session import get_db, leave, outside


@pytest.fixture(autouse=True)
def one_at_a_time(monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_pool_size", 1)
    monkeypatch.setattr(settings, "db_max_overflow", 0)
    monkeypatch.setattr(session, "WAIT_S", 0.05)


def _run(story: Callable[[], Awaitable[None]]) -> None:
    anyio.run(story)


def test_the_next_one_waits_and_is_told_when_it_takes_too_long() -> None:
    async def story() -> None:
        first, second, third = get_db(), get_db(), get_db()
        await anext(first)
        with pytest.raises(AppError) as refused:
            await anext(second)
        assert refused.value.code == "SERVICE_UNAVAILABLE"
        assert refused.value.headers == {"Retry-After": "3"}
        await first.aclose()
        await anext(third)
        await third.aclose()

    _run(story)


def test_somebody_else_comes_in_during_long_work() -> None:
    async def story() -> None:
        first = get_db()
        db = await anext(first)
        async with outside(db):
            second = get_db()
            await anext(second)
            await second.aclose()
        with pytest.raises(AppError):
            await anext(get_db())  # the first one is back
        leave(db)
        leave(db)  # once more does no harm
        third = get_db()
        await anext(third)
        await first.aclose()
        await third.aclose()

    _run(story)


def test_work_that_fails_outside_leaves_nothing_behind() -> None:
    async def story() -> None:
        for _ in range(3):
            one = get_db()
            db = await anext(one)
            with pytest.raises(ValueError, match="broken"):
                async with outside(db):
                    raise ValueError("broken")
            await one.aclose()

    _run(story)


def test_a_connection_that_does_not_come_is_no_crash() -> None:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/")
    def busy() -> None:
        raise PoolTimeout("QueuePool limit reached")

    answer = TestClient(app).get("/")
    assert answer.status_code == 503 and answer.headers["retry-after"] == "3"
    assert answer.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
