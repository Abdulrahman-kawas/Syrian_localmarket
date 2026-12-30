"""Nearest offers inside one kind of food, however rare it is.

Revision ID: 0007_category_index
Revises: 0006_map_index
"""

from __future__ import annotations

from alembic import op

revision = "0007_category_index"
down_revision = "0006_map_index"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_listings_category_geo ON listings"
        " USING gist (category, geo) WHERE status = 'active'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_listings_category_geo")
