"""Create, migrate and compare databases for tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from alembic.config import Config
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.pool import NullPool

BACKEND = Path(__file__).resolve().parents[1]


def sibling(url: str, name: str) -> str:
    return make_url(url).set(database=name).render_as_string(hide_password=False)


def database_name(url: str) -> str:
    name = make_url(url).database
    assert name, "the database URL must name a database"
    return name


def _server(url: str) -> Any:
    """A connection outside any transaction, to a database that always exists."""
    engine = create_engine(
        sibling(url, "postgres"), isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    return engine.connect()


def create_if_missing(url: str) -> None:
    with _server(url) as server:
        found = server.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": database_name(url)}
        )
        if not found:
            server.execute(text(f'CREATE DATABASE "{database_name(url)}"'))


def recreate(url: str) -> None:
    drop(url)
    create_if_missing(url)


def drop(url: str) -> None:
    with _server(url) as server:
        server.execute(text(f'DROP DATABASE IF EXISTS "{database_name(url)}" WITH (FORCE)'))


def alembic_config(url: str) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    config.attributes["database_url"] = url
    config.attributes["skip_logging"] = True
    return config


def run_sql_file(url: str, path: Path) -> None:
    engine = create_engine(url, poolclass=NullPool)
    with engine.begin() as connection:
        connection.exec_driver_sql(path.read_text(encoding="utf-8"))


_OWN_RELATIONS = """
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND NOT EXISTS (
        SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype = 'e')
"""

_CATALOG = {
    "tables": f"SELECT relname, relkind, relpersistence, relrowsecurity, reloptions {_OWN_RELATIONS}"
    " AND relkind IN ('r', 'p', 'v', 'm', 'S')",
    "columns": f"""
        SELECT o.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
               a.attidentity, a.attgenerated, pg_get_expr(ad.adbin, ad.adrelid)
        FROM (SELECT c.oid, c.relname {_OWN_RELATIONS} AND c.relkind IN ('r', 'p')) o
        JOIN pg_attribute a ON a.attrelid = o.oid AND a.attnum > 0 AND NOT a.attisdropped
        LEFT JOIN pg_attrdef ad ON ad.adrelid = o.oid AND ad.adnum = a.attnum
    """,
    "constraints": f"""
        SELECT o.relname, k.conname, pg_get_constraintdef(k.oid), k.convalidated
        FROM (SELECT c.oid, c.relname {_OWN_RELATIONS}) o JOIN pg_constraint k ON k.conrelid = o.oid
    """,
    "indexes": "SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'",
    "enums": """
        SELECT t.typname, e.enumsortorder::text, e.enumlabel
        FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid
        JOIN pg_namespace n ON n.oid = t.typnamespace WHERE n.nspname = 'public'
    """,
    "triggers": "SELECT tgrelid::regclass::text, tgname, pg_get_triggerdef(oid)"
    " FROM pg_trigger WHERE NOT tgisinternal",
    "functions": """
        SELECT p.proname, pg_get_functiondef(p.oid)
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.prokind IN ('f', 'p') AND NOT EXISTS (
            SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')
    """,
    "extensions": "SELECT extname, extversion FROM pg_extension",
}


def snapshot(url: str) -> dict[str, set[tuple[Any, ...]]]:
    """Everything that makes up the schema, except the order of columns."""
    engine = create_engine(url, poolclass=NullPool)
    with engine.connect() as connection:
        return {
            kind: {
                tuple(tuple(v) if isinstance(v, list) else v for v in row)
                for row in connection.execute(text(query))
            }
            for kind, query in _CATALOG.items()
        }
