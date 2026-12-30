"""Counting offers per map tile from the index alone.

Revision ID: 0006_map_index
Revises: 0005_lookup_indexes
"""

from __future__ import annotations

from alembic import op

revision = "0006_map_index"
down_revision = "0005_lookup_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_listings_tiles ON listings (tile_x, tile_y)"
        " INCLUDE (pickup_end, offer_type, category) WHERE status = 'active'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_listings_tiles")
