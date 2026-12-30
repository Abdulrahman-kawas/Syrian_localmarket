"""New and existing databases must end up with exactly the same schema."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from tests.conftest import TEST_DATABASE_URL
from tests.databases import (
    BACKEND,
    alembic_config,
    database_name,
    drop,
    recreate,
    run_sql_file,
    sibling,
    snapshot,
)

_FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def empty_database():
    """Factory for throw-away databases beside the test database."""
    made: list[str] = []

    def make(suffix: str) -> str:
        url = sibling(TEST_DATABASE_URL, f"{database_name(TEST_DATABASE_URL)}_{suffix}")
        recreate(url)
        made.append(url)
        return url

    yield make
    for url in made:
        drop(url)


def test_fresh_and_upgraded_databases_are_identical(empty_database) -> None:
    fresh = empty_database("fresh")
    command.upgrade(alembic_config(fresh), "head")

    legacy = empty_database("legacy")
    run_sql_file(legacy, _FIXTURES / "legacy_schema.sql")
    run_sql_file(legacy, _FIXTURES / "legacy_rows.sql")
    command.upgrade(alembic_config(legacy), "head")

    a, b = snapshot(fresh), snapshot(legacy)
    assert len(a["tables"]) > 16, "the snapshot must really see the tables"
    for kind in a:
        assert a[kind] - b[kind] == set(), f"only in a fresh database: {kind}"
        assert b[kind] - a[kind] == set(), f"only in an upgraded database: {kind}"


def test_frozen_baseline_equals_what_the_original_code_built(empty_database) -> None:
    """0001 + 0002 today == the dump taken from the original, unfrozen migrations."""
    frozen = empty_database("frozen")
    command.upgrade(alembic_config(frozen), "0002_user_location")
    original = empty_database("original")
    run_sql_file(original, _FIXTURES / "legacy_schema.sql")
    assert snapshot(frozen) == snapshot(original)


def test_every_old_row_is_kept(empty_database) -> None:
    legacy = empty_database("rows")
    run_sql_file(legacy, _FIXTURES / "legacy_schema.sql")
    run_sql_file(legacy, _FIXTURES / "legacy_rows.sql")
    engine = create_engine(legacy, poolclass=NullPool)
    with engine.connect() as connection:
        old = {
            table: connection.scalar(text(f"SELECT count(*) FROM {table}"))
            for table in ("users", "sellers", "products", "transactions", "messages")
            + ("product_qr", "price_history", "reviews", "complaints", "conversations")
        }
    assert all(old.values())
    command.upgrade(alembic_config(legacy), "head")

    with engine.connect() as connection:

        def one(query: str):
            return connection.scalar(text(query))

        assert one("SELECT count(*) FROM users") == old["users"]
        assert one("SELECT count(*) FROM providers") == old["sellers"]
        assert one("SELECT count(*) FROM listings WHERE status = 'withdrawn'") == old["products"]
        assert one("SELECT count(*) FROM claims") == old["transactions"]
        assert one("SELECT count(*) FROM custody_events WHERE event = 'legacy'") == 2
        assert one("SELECT count(*) FROM reports") == old["complaints"]
        for table, rows in old.items():
            if table != "users":
                kept = one(f"SELECT count(*) FROM legacy_rows WHERE source = '{table}'")
                assert kept == rows, table
        # The oldest proven account keeps the shared number; the other account survives.
        phones = connection.execute(text("SELECT phone FROM users ORDER BY id")).scalars().all()
        assert phones == ["+963944000001", "+963944000002", None, "+963944000004", "+963944000005"]
        assert one("SELECT count(*) FROM users WHERE role = 'admin'") == 1
        assert one("SELECT governorate FROM providers") == "SY-DI"
        states = connection.execute(text("SELECT state, method FROM claims ORDER BY id")).all()
        assert states == [("completed", "legacy"), ("expired", None)]
        assert one("SELECT qty_handed FROM listings WHERE title = 'خبز'") == 3


def test_the_old_rows_form_a_valid_chain(empty_database) -> None:
    from sqlalchemy.orm import Session

    from app.services.custody import chain_is_valid

    legacy = empty_database("chain")
    run_sql_file(legacy, _FIXTURES / "legacy_schema.sql")
    run_sql_file(legacy, _FIXTURES / "legacy_rows.sql")
    command.upgrade(alembic_config(legacy), "head")
    with Session(create_engine(legacy, poolclass=NullPool)) as session:
        listing = session.scalar(text("SELECT listing_id FROM custody_events LIMIT 1"))
        assert chain_is_valid(session, listing)


def test_early_revisions_go_back_and_the_marketplace_refuses(empty_database) -> None:
    url = empty_database("down")
    command.upgrade(alembic_config(url), "head")
    before = snapshot(url)
    with pytest.raises(RuntimeError, match="Restore a backup"):
        command.downgrade(alembic_config(url), "base")
    assert snapshot(url) == before

    early = empty_database("early")
    command.upgrade(alembic_config(early), "0003_platform")
    command.downgrade(alembic_config(early), "base")
    left = snapshot(early)
    assert {row[0] for row in left["tables"]} == {"alembic_version"}
    assert left["enums"] == set()
    assert left["functions"] == set()


def test_models_match_the_migrated_schema(migrated_database) -> None:
    from app.models import Base

    engine = create_engine(migrated_database, poolclass=NullPool)
    with engine.connect() as connection:
        context = MigrationContext.configure(
            connection,
            opts={
                "compare_type": True,
                "include_object": lambda obj, name, type_, *_: not (
                    type_ == "table" and name == "spatial_ref_sys"
                ),
            },
        )
        assert compare_metadata(context, Base.metadata) == []


def test_servers_starting_together_migrate_once(empty_database) -> None:
    """Every container migrates on boot; the lock makes the second one wait."""
    import os

    url = empty_database("race")
    runs = [
        subprocess.Popen(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=BACKEND,
            env={**os.environ, "DATABASE_URL": url},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        for _ in range(3)
    ]
    for run in runs:
        output, _ = run.communicate(timeout=60)
        assert run.returncode == 0, output
