"""Nearest offers inside one governorate, and finding people and shops by name.

Revision ID: 0005_lookup_indexes
Revises: 0004_marketplace
"""

from __future__ import annotations

from alembic import op

revision = "0005_lookup_indexes"
down_revision = "0004_marketplace"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        "CREATE INDEX ix_listings_governorate_geo ON listings"
        " USING gist (governorate, geo) WHERE status = 'active'"
    )
    op.execute(
        "CREATE INDEX ix_users_name ON users"
        " USING gin (ar_tokens(first_name || ' ' || last_name))"
    )
    op.execute("CREATE INDEX ix_providers_name ON providers USING gin (ar_tokens(name))")


def downgrade() -> None:
    # The extension stays: something else in the database may use it by now.
    op.execute("DROP INDEX ix_providers_name")
    op.execute("DROP INDEX ix_users_name")
    op.execute("DROP INDEX ix_listings_governorate_geo")
