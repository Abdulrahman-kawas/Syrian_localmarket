"""Search functions, Syrian calendar date and shared rate-limit store.

Nothing here touches existing tables. The SQL bodies use BEGIN ATOMIC / RETURN, so
their references are bound at creation and survive pg_restore's empty search_path.

Revision ID: 0003_platform
Revises: 0002_user_location
Create Date: 2026-12-27
"""

from __future__ import annotations

from alembic import op

revision = "0003_platform"
down_revision = "0002_user_location"
branch_labels = None
depends_on = None

# Copied from app.core.arabic on purpose: a migration must not change when the app does.
_STRIP = r"\0610-\061A\0621\0640\064B-\065F\0670\06D6-\06ED\200B-\200F\202A-\202E\2066-\2069\FEFF"
_FROM = (
    r"\0622\0623\0625\0671\0649\0629\0624\0626\06A9\06CC\06C1"
    r"\0660\0661\0662\0663\0664\0665\0666\0667\0668\0669"
    r"\06F0\06F1\06F2\06F3\06F4\06F5\06F6\06F7\06F8\06F9"
)
_TO = r"\0627\0627\0627\0627\064A\0647\0648\064A\0643\064A\0647" + "0123456789" * 2
_WORD = (
    r"0-9A-Za-z\00C0-\00D6\00D8-\00F6\00F8-\00FF"
    r"\0622-\063A\0641-\064A\0660-\0669\0671-\06D3\06D5\06F0-\06F9"
)
_ARTICLE = r"^(?:[\0648\0641\0628\0643]?[\0627\0671]\0644|\0644\0644)(?=.{2})"

_AR_STRIP = f"""
CREATE FUNCTION ar_strip(input text) RETURNS text
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
RETURN regexp_replace(normalize(input, NFKC), U&'[{_STRIP}]' COLLATE "C", '', 'g')
"""

_AR_FOLD = f"""
CREATE FUNCTION ar_fold(input text) RETURNS text
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
RETURN lower(translate(ar_strip(input), U&'{_FROM}', U&'{_TO}') COLLATE "C")
"""

# The article is removed before folding, while the hamza still tells "the" from a word
# that merely starts with the same letters. array_to_tsvector drops duplicates itself.
_AR_TOKENS = f"""
CREATE FUNCTION ar_tokens(input text) RETURNS tsvector
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
BEGIN ATOMIC
    SELECT array_to_tsvector(coalesce(array_agg(DISTINCT ar_fold(form)), '{{}}'::text[]))
    FROM (
        SELECT left(piece, 64) AS word
        FROM regexp_split_to_table(ar_strip(input), U&'[^{_WORD}]+' COLLATE "C") AS piece
        WHERE piece <> ''
    ) AS words
    CROSS JOIN LATERAL (
        VALUES (word), (regexp_replace(word, U&'{_ARTICLE}' COLLATE "C", ''))
    ) AS forms(form);
END
"""


def upgrade() -> None:
    connection = op.get_bind()
    connection.exec_driver_sql(_AR_STRIP)
    connection.exec_driver_sql(_AR_FOLD)
    connection.exec_driver_sql(_AR_TOKENS)
    connection.exec_driver_sql(
        "CREATE FUNCTION syria_today() RETURNS date LANGUAGE sql STABLE PARALLEL SAFE "
        "RETURN (now() AT TIME ZONE 'Asia/Damascus')::date"
    )
    # UNLOGGED: losing counters in a crash is harmless, writing them to WAL is not free.
    # One row per caller holding the times of its recent hits, so the window is exact.
    connection.exec_driver_sql(
        "CREATE UNLOGGED TABLE rate_hits ("
        " key text CONSTRAINT rate_hits_pkey PRIMARY KEY,"
        " hits timestamptz[] NOT NULL,"
        " expires_at timestamptz NOT NULL)"
    )
    connection.exec_driver_sql("CREATE INDEX ix_rate_hits_expires_at ON rate_hits (expires_at)")


def downgrade() -> None:
    op.execute("DROP TABLE rate_hits")
    op.execute("DROP FUNCTION syria_today()")
    op.execute("DROP FUNCTION ar_tokens(text)")
    op.execute("DROP FUNCTION ar_fold(text)")
    op.execute("DROP FUNCTION ar_strip(text)")
