"""Getting in with an e-mail address: Google or a code (docs/CONTRACT.md 18.1).

Revision ID: 0011_sign_in
Revises: 0010_market
"""

from __future__ import annotations

from alembic import op

revision = "0011_sign_in"
down_revision = "0010_market"
branch_labels = None
depends_on = None

# The same as app.core.email.email_key.
_KEY = """
    CASE WHEN split_part(lower(trim(email)), '@', 2) IN ('gmail.com', 'googlemail.com')
         THEN replace(split_part(split_part(lower(trim(email)), '@', 1), '+', 1), '.', '')
              || '@gmail.com'
         ELSE lower(trim(email))
    END
"""

_UP = (
    "ALTER TABLE users ADD COLUMN email_key VARCHAR(254)",
    "ALTER TABLE users ADD COLUMN google_sub VARCHAR(255)",
    "ALTER TABLE users ADD CONSTRAINT uq_users_google_sub UNIQUE (google_sub)",
    f"UPDATE users SET email_key = {_KEY} WHERE email IS NOT NULL",
    # Two ways to write one mailbox, both proven: the older account keeps it.
    """
    UPDATE users SET email = NULL, email_key = NULL, email_verified_at = NULL
    WHERE id IN (
        SELECT id FROM (
            SELECT id, row_number() OVER (
                PARTITION BY email_key ORDER BY email_verified_at, created_at, id
            ) AS place
            FROM users WHERE email_verified_at IS NOT NULL AND email_key IS NOT NULL
        ) AS proven
        WHERE place > 1
    )
    """,
    "DROP INDEX uq_users_email",
    "CREATE UNIQUE INDEX uq_users_email_key ON users (email_key)"
    " WHERE email_verified_at IS NOT NULL",
    "CREATE INDEX ix_users_email_key ON users (email_key)",
    "DROP INDEX uq_users_phone",
    "CREATE UNIQUE INDEX uq_users_phone ON users (phone) WHERE phone_verified_at IS NOT NULL",
    "CREATE INDEX ix_users_phone ON users (phone)",
    """
    CREATE TABLE sign_in_codes (
        id UUID NOT NULL,
        email_key VARCHAR(254) NOT NULL,
        target VARCHAR(254) NOT NULL,
        network VARCHAR(80) NOT NULL,
        tries JSONB NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        expires_at TIMESTAMPTZ NOT NULL,
        used_at TIMESTAMPTZ,
        CONSTRAINT pk_sign_in_codes PRIMARY KEY (id)
    )
    """,
    "CREATE INDEX ix_sign_in_codes_key ON sign_in_codes (email_key, created_at)",
)

_DOWN = (
    "DROP TABLE sign_in_codes",
    "DROP INDEX ix_users_phone",
    "DROP INDEX uq_users_phone",
    # Unproven numbers and addresses may stand on several accounts by now; one keeps it.
    """
    UPDATE users SET phone = NULL WHERE id IN (
        SELECT id FROM (
            SELECT id, row_number() OVER (
                PARTITION BY phone ORDER BY phone_verified_at NULLS LAST, created_at, id
            ) AS place
            FROM users WHERE verified_at IS NOT NULL AND phone IS NOT NULL
        ) AS holders
        WHERE place > 1
    )
    """,
    """
    UPDATE users SET email = NULL WHERE id IN (
        SELECT id FROM (
            SELECT id, row_number() OVER (
                PARTITION BY lower(email) ORDER BY email_verified_at NULLS LAST, created_at, id
            ) AS place
            FROM users WHERE verified_at IS NOT NULL AND email IS NOT NULL
        ) AS holders
        WHERE place > 1
    )
    """,
    "UPDATE users SET email = lower(email) WHERE email <> lower(email)",
    "CREATE UNIQUE INDEX uq_users_phone ON users (phone) WHERE verified_at IS NOT NULL",
    "DROP INDEX ix_users_email_key",
    "DROP INDEX uq_users_email_key",
    "CREATE UNIQUE INDEX uq_users_email ON users (email) WHERE verified_at IS NOT NULL",
    "ALTER TABLE users DROP COLUMN google_sub",
    "ALTER TABLE users DROP COLUMN email_key",
)


def upgrade() -> None:
    for statement in _UP:
        op.execute(statement)


def downgrade() -> None:
    for statement in _DOWN:
        op.execute(statement)
