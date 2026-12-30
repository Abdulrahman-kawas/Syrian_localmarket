"""Request budgets: the three stores, and the limits when they are switched on."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from app.core import rate_limit, security
from app.core.config import settings
from tests.conftest import requires_db


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@pytest.fixture(scope="module")
def redis_url(tmp_path_factory) -> Iterator[str]:
    """TEST_REDIS_URL, or a real server started for these tests."""
    given = os.environ.get("TEST_REDIS_URL")
    if given:
        yield given
        return
    program = shutil.which("redis-server")
    assert program, "install redis-server, or point TEST_REDIS_URL at a running one"
    port = _free_port()
    folder = tmp_path_factory.mktemp("redis")
    server = subprocess.Popen(
        [program, "--port", str(port), "--bind", "127.0.0.1", "--save", "", "--dir", str(folder)],
        stdout=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.05)
        yield f"redis://127.0.0.1:{port}/0"
    finally:
        server.terminate()
        server.wait(timeout=10)


@pytest.fixture(params=["memory", "postgres", "redis"])
def store(request, clean_tables) -> rate_limit.Store:
    if request.param == "memory":
        return rate_limit.MemoryStore()
    if request.param == "postgres":
        return rate_limit.PostgresStore()
    return rate_limit.RedisStore(request.getfixturevalue("redis_url"))


def test_a_window_slides(store: rate_limit.Store) -> None:
    key = f"test:{uuid.uuid4()}"
    assert [store.hit(key, 3, 2) for _ in range(3)] == [0, 0, 0]
    wait = store.hit(key, 3, 2)
    assert 0 < wait <= 2
    assert store.hit(f"{key}-other", 3, 2) == 0
    time.sleep(wait + 0.05)
    assert store.hit(key, 3, 2) == 0


def test_no_more_than_the_limit_even_at_once(store: rate_limit.Store) -> None:
    key = f"test:{uuid.uuid4()}"
    with ThreadPoolExecutor(16) as pool:
        waits = list(pool.map(lambda _: store.hit(key, 10, 60), range(64)))
    assert sum(wait == 0 for wait in waits) == 10


def test_memory_does_not_grow_for_ever() -> None:
    store = rate_limit.MemoryStore(max_keys=100)
    for number in range(1_000):
        store.hit(str(number), 5, 60)
    assert len(store._hits) == 100


@requires_db
def test_a_dead_redis_does_not_open_the_door() -> None:
    nobody = rate_limit.RedisStore(f"redis://127.0.0.1:{_free_port()}/0")
    store = rate_limit.FallbackStore([nobody, rate_limit.PostgresStore()])
    assert [store.hit("test:x", 2, 60) > 0 for _ in range(4)] == [False, False, True, True]


# --- Through the API ----------------------------------------------------------
@pytest.fixture
def limited(monkeypatch, client, clean_tables):
    """The app as it is deployed: limits on, one proxy in front."""
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    monkeypatch.setattr(rate_limit, "_memory", rate_limit.MemoryStore())
    # Slow on purpose, and not what these tests are about.
    monkeypatch.setattr(security, "verify_password", lambda *_: False)
    rate_limit.shared_store.cache_clear()
    yield client
    rate_limit.shared_store.cache_clear()


def _login(client, identifier: str, forwarded: str):
    return client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": "wrong-password"},
        headers={"X-Forwarded-For": forwarded},
    )


def test_ten_tries_per_account_wherever_they_come_from(limited) -> None:
    answers = [_login(limited, "0944000111", f"203.0.113.{n}") for n in range(12)]
    assert [a.status_code for a in answers] == [401] * 10 + [429] * 2
    refused = answers[-1]
    assert refused.json()["error"]["code"] == "RATE_LIMITED"
    assert 0 < int(refused.headers["Retry-After"]) <= 600
    # The same number written differently is the same account; another one is not.
    assert _login(limited, "+963 944 000 111", "203.0.113.99").status_code == 429
    assert _login(limited, "0944000112", "203.0.113.99").status_code == 401


def test_an_invented_address_buys_no_more_tries(limited) -> None:
    """Every request claims another origin; the entry our proxy added stays the same."""
    answers = [
        _login(limited, f"09440{n:05d}", f"198.51.100.{n}, 203.0.113.7").status_code
        for n in range(62)
    ]
    assert answers == [401] * 60 + [429] * 2
    assert _login(limited, "0944999999", "203.0.113.8").status_code == 401


def test_addresses_and_numbers_are_not_stored(limited, db) -> None:
    _login(limited, "0944000111", "203.0.113.7")
    keys = db.scalars(text("SELECT key FROM rate_hits")).all()
    assert len(keys) == 2
    assert not any("944000111" in key or "203.0.113.7" in key for key in keys)


def test_everybody_shares_the_road(limited) -> None:
    """300 reads a minute for a visitor, counted per address."""
    headers = {"X-Forwarded-For": "203.0.113.7"}
    answers = [limited.get("/api/v1/categories", headers=headers).status_code for _ in range(302)]
    assert answers == [200] * 300 + [429] * 2
    elsewhere = limited.get("/api/v1/categories", headers={"X-Forwarded-For": "203.0.113.8"})
    assert elsewhere.status_code == 200


def test_signs_of_life_are_never_refused(limited) -> None:
    headers = {"X-Forwarded-For": "203.0.113.7"}
    answers = {limited.get("/health/live", headers=headers).status_code for _ in range(320)}
    assert answers == {200}
