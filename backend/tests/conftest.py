"""Shared pytest fixtures.

Unit tests run anywhere. Integration tests are marked ``requires_db`` and FAIL when
PostGIS is unreachable, so a green run always means they really ran.

They empty every table, so they never touch the database the app itself uses: they take
TEST_DATABASE_URL, or else create ``<name>_test`` next to the one in DATABASE_URL.
"""

from __future__ import annotations

import os
import tempfile

import pytest

from tests.databases import alembic_config, create_if_missing, database_name, sibling

_DEFAULT_URL = "postgresql+psycopg2://localmarket:localmarket@localhost:5432/localmarket"


def _test_database_url() -> str:
    chosen = os.environ.get("TEST_DATABASE_URL")
    if chosen:
        return chosen
    url = os.environ.get("DATABASE_URL") or _DEFAULT_URL
    name = database_name(url)
    return url if name.endswith("_test") else sibling(url, f"{name}_test")


# Everything below must be in place BEFORE any app module loads its settings.
TEST_DATABASE_URL = _test_database_url()
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["PASSWORD_SIGN_IN"] = "all"
os.environ["GOOGLE_CLIENT_IDS"] = "website.example,android.example"
# Test-only secrets, the public ones of docs/contract/vectors.json.
os.environ["JWT_SECRET_KEY"] = "only-for-tests-only-for-tests-only-for-tests"
os.environ["PROOF_PEPPER"] = "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f"
os.environ["QR_SIGNING_KEY"] = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
os.environ["LOCAL_MEDIA_ROOT"] = tempfile.mkdtemp(prefix="lm-media-")

requires_db = pytest.mark.usefixtures("clean_tables")


@pytest.fixture(scope="session")
def migrated_database() -> str:
    """The test database, created if needed and brought to the newest schema."""
    from alembic import command

    create_if_missing(TEST_DATABASE_URL)
    command.upgrade(alembic_config(TEST_DATABASE_URL), "head")
    return TEST_DATABASE_URL


@pytest.fixture
def clean_tables(migrated_database):
    """Empty every app table before the test."""
    from sqlalchemy import text

    from app.db.session import engine
    from app.models import Base

    names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        # The custody triggers forbid this; only a superuser may step around them.
        connection.execute(text("SET LOCAL session_replication_role = replica"))
        connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db(clean_tables):
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def nothing_kept():
    """Answers that the server keeps for a minute must not reach the next test."""
    from app.services import map as offers_map
    from app.services import teasers

    offers_map.cache.clear()
    teasers.forget()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)


@pytest.fixture
def world(clean_tables, client):
    from tests.world import World

    return World(client)


@pytest.fixture
def travel(monkeypatch):
    """Move the app's clock: ``travel(minutes=11)``. Moves add up."""
    from datetime import UTC, datetime, timedelta

    from app.core import clock

    offset = timedelta()
    monkeypatch.setattr(clock, "utcnow", lambda: datetime.now(UTC) + offset)

    def move(**amount: float) -> None:
        nonlocal offset
        offset += timedelta(**amount)

    return move
