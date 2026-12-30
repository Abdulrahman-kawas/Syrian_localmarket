"""Addresses in parts, streets, and shops by place (docs/CONTRACT.md, section 19).

Revision ID: 0014_streets
Revises: 0013_delivery
"""

from __future__ import annotations

from alembic import op

revision = "0014_streets"
down_revision = "0013_delivery"
branch_labels = None
depends_on = None

_UP = (
    "ALTER TABLE providers ADD COLUMN address JSONB, ADD COLUMN street_key VARCHAR(100)",
    "ALTER TABLE listings ADD COLUMN address JSONB",
    # A verified shop that wants to stand somewhere else: from, to, distance, new address.
    "ALTER TABLE verifications ADD COLUMN move JSONB",
    # Every shop on the map, also without an offer. Homes are not even in the index.
    """
    CREATE INDEX ix_providers_spot ON providers
        USING gist (ST_SetSRID(ST_MakePoint(lng, lat), 4326))
        WHERE kind <> 'individual' AND suspended_at IS NULL
    """,
    "CREATE INDEX ix_providers_street_key ON providers (street_key) WHERE street_key IS NOT NULL",
    # Folding a name takes about twenty times what the planner assumed, so inside a crowded
    # view it read every shop instead of joining the two indexes: 690 ms, now 12.
    "ALTER FUNCTION ar_tokens(text) COST 2000",
    """
    CREATE TABLE geo_streets (
        id UUID NOT NULL,
        name_ar VARCHAR(80) NOT NULL,
        name_en VARCHAR(120),
        name_key VARCHAR(100) NOT NULL,
        search VARCHAR(240) NOT NULL,
        governorate VARCHAR(5) NOT NULL,
        area_ar VARCHAR(80) NOT NULL,
        area_en VARCHAR(80) NOT NULL,
        geom geometry(MULTILINESTRING, 4326) NOT NULL,
        source VARCHAR(10) NOT NULL,
        uses INTEGER NOT NULL,
        CONSTRAINT pk_geo_streets PRIMARY KEY (id),
        CONSTRAINT ck_geo_streets_source CHECK (source IN ('osm', 'shops'))
    )
    """,
    "CREATE INDEX ix_geo_streets_geom ON geo_streets USING gist (geom)",
    "CREATE INDEX ix_geo_streets_name_key ON geo_streets (name_key)",
    "CREATE INDEX ix_geo_streets_search ON geo_streets USING gin (search gin_trgm_ops)",
)
_DOWN = (
    "DROP TABLE geo_streets",
    "ALTER FUNCTION ar_tokens(text) COST 100",
    "DROP INDEX ix_providers_street_key",
    "DROP INDEX ix_providers_spot",
    "ALTER TABLE verifications DROP COLUMN move",
    "ALTER TABLE listings DROP COLUMN address",
    "ALTER TABLE providers DROP COLUMN street_key, DROP COLUMN address",
)


def upgrade() -> None:
    for statement in _UP:
        op.execute(statement)


def downgrade() -> None:
    for statement in _DOWN:
        op.execute(statement)
