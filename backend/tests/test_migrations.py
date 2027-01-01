"""New and existing databases must end up with exactly the same schema."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, make_url, text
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


def test_an_owner_without_superuser_rights_can_migrate(empty_database) -> None:
    """Rented databases give no more than that. PostGIS is the one thing somebody else has
    to switch on; the other extensions may be created by the owner."""
    whole = empty_database("whole")
    command.upgrade(alembic_config(whole), "head")
    url = empty_database("owned")
    role = database_name(url)
    admin = create_engine(url, poolclass=NullPool)
    with admin.begin() as connection:
        connection.execute(text(f'DROP ROLE IF EXISTS "{role}"'))
        connection.execute(text(f"CREATE ROLE \"{role}\" LOGIN NOSUPERUSER PASSWORD 'owner'"))
        connection.execute(text(f'ALTER DATABASE "{role}" OWNER TO "{role}"'))
        connection.execute(text("CREATE EXTENSION postgis"))
    try:
        owner = make_url(url).set(username=role, password="owner")
        as_owner = alembic_config(owner.render_as_string(hide_password=False))
        command.upgrade(as_owner, "head")
        assert snapshot(url) == snapshot(whole)
        command.downgrade(as_owner, "0007_category_index")
        command.upgrade(as_owner, "head")
        assert snapshot(url) == snapshot(whole)
    finally:
        drop(url)
        with create_engine(whole, poolclass=NullPool).begin() as connection:
            connection.execute(text(f'DROP ROLE "{role}"'))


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


def test_trust_starts_with_everything_that_already_happened(world) -> None:
    """0008 counts the old claims exactly as the app counts new ones."""
    from app.db.session import engine
    from tests.world import number_now, ok

    baker, buyer = world.person("أحمد"), world.person("سامية")
    shop = baker.open_shop()
    bread = baker.sell(shop["id"])
    for taker in (buyer, buyer, world.person()):
        world.deal(baker, bread, taker)
    ok(baker.finish(buyer.claim(bread), "attest"))  # nobody confirmed it
    disputed = []
    for _ in range(2):
        claim = buyer.claim(bread)
        ok(baker.finish(claim, "attest"))
        ok(buyer.act(claim, "confirm", {"agree": False}))
        disputed.append(claim)
    admin = world.admin()
    reports = admin.get("/admin/reports", kind="disputed_handover")["items"]
    for report, status in zip(reports, ("dismissed", "resolved"), strict=True):
        ok(admin.request("PATCH", f"/admin/reports/{report['id']}", json={"status": status}))
    giver, taker, _, claim = world.agreed()
    ok(giver.finish(claim, "live_type", number=number_now(claim)))

    def numbers() -> list[Any]:
        with engine.connect() as connection:
            return [
                connection.execute(text(query)).all()
                for query in (
                    "SELECT id, deals_count, people_count, last_deal_at FROM providers ORDER BY id",
                    "SELECT id, last_upheld_at IS NOT NULL FROM providers ORDER BY id",
                    "SELECT * FROM deal_pairs ORDER BY provider_id, user_id",
                    "SELECT id, counted FROM claims ORDER BY id",
                )
            ]

    before = numbers()
    assert sorted(row[1:3] for row in before[0]) == [(1, 1), (4, 2)]
    config = alembic_config(TEST_DATABASE_URL)
    try:
        command.downgrade(config, "0007_category_index")
    finally:
        command.upgrade(config, "head")
    assert numbers() == before
    with engine.connect() as connection:
        left = connection.execute(
            text(
                "SELECT kind, now() - verify_from < interval '1 minute' FROM providers ORDER BY kind"
            )
        ).all()
        assert left == [("bakery", True), ("individual", None)], "businesses get their days now"
        titles = text("SELECT bool_or(title_counted), bool_or(fact_written) FROM listings")
        assert connection.execute(titles).one() == (False, False), "the worker counts them all"


def test_accounts_of_one_mailbox_and_back_again(empty_database) -> None:
    """0011: one proven owner per mailbox. A typed address or number may stand twice."""
    url = empty_database("mailbox")
    command.upgrade(alembic_config(url), "0010_market")
    people = [
        # name, phone, proven, email, proven
        ("older", "+963944000001", True, "lay.la@gmail.com", "2026-01-01"),
        ("newer", None, False, "layla+x@googlemail.com", "2026-02-01"),
        ("other", "+963944000002", True, "Lay.La@example.com", "2026-01-01"),
        ("typed", "+963944000003", True, "someone@gmail.com", None),
        ("fresh", "+963944000004", False, None, None),
    ]
    insert = text(
        "INSERT INTO users (id, first_name, last_name, phone, phone_verified_at, email,"
        " email_verified_at, password_hash, locale, role, verified_at, created_at)"
        " VALUES (gen_random_uuid(), :name, '', :phone, CASE WHEN :proven THEN now() END, :email,"
        " CAST(:at AS timestamptz), '!', 'ar', 'user', now(), now())"
    )
    engine = create_engine(url, poolclass=NullPool)
    with engine.begin() as connection:
        for name, phone, proven, email, at in people:
            row = {"name": name, "phone": phone, "proven": proven, "email": email, "at": at}
            connection.execute(insert, row)
    command.upgrade(alembic_config(url), "0011_sign_in")

    def kept() -> dict[str, tuple[str | None, str | None]]:
        with engine.connect() as connection:
            rows = connection.execute(text("SELECT first_name, email, email_key FROM users"))
            return {row.first_name: (row.email, row.email_key) for row in rows}

    assert kept() == {
        "older": ("lay.la@gmail.com", "layla@gmail.com"),
        "newer": (None, None),
        "other": ("Lay.La@example.com", "lay.la@example.com"),
        "typed": ("someone@gmail.com", "someone@gmail.com"),
        "fresh": (None, None),
    }
    with engine.begin() as connection:
        connection.execute(text("UPDATE users SET email = 'someone@gmail.com' WHERE email IS NULL"))
        connection.execute(text("UPDATE users SET phone = '+963944000004' WHERE phone IS NULL"))
    command.downgrade(alembic_config(url), "0010_market")
    with engine.connect() as connection:
        count = text("SELECT count(phone) AS phones, count(email) AS emails FROM users")
        assert tuple(connection.execute(count).one()) == (4, 3), "one holder for each"
    command.upgrade(alembic_config(url), "head")
    engine.dispose()
