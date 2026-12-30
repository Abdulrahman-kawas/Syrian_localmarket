"""What the market shows, without anybody in it (docs/CONTRACT.md 14.5).

Revision ID: 0010_market
Revises: 0009_products
"""

from __future__ import annotations

from alembic import op

revision = "0010_market"
down_revision = "0009_products"
branch_labels = None
depends_on = None

_UP = (
    """
    CREATE TABLE market_facts (
        id BIGINT GENERATED ALWAYS AS IDENTITY,
        day DATE NOT NULL,
        hour SMALLINT NOT NULL,
        governorate VARCHAR(5) NOT NULL,
        area_ar VARCHAR(80) NOT NULL,
        area_en VARCHAR(80) NOT NULL,
        provider_kind VARCHAR(20) NOT NULL,
        category VARCHAR(20) NOT NULL,
        product_id UUID,
        offer_type VARCHAR(4) NOT NULL,
        price NUMERIC(12, 2),
        original_price NUMERIC(12, 2),
        discount_percent SMALLINT,
        unit VARCHAR(30),
        quantity INTEGER NOT NULL,
        handed INTEGER NOT NULL,
        handovers INTEGER NOT NULL,
        minutes_to_first INTEGER,
        minutes_to_last INTEGER,
        days_to_expiry INTEGER,
        CONSTRAINT pk_market_facts PRIMARY KEY (id),
        CONSTRAINT fk_market_facts_product_id FOREIGN KEY (product_id) REFERENCES products (id)
    )
    """,
    "CREATE INDEX ix_market_facts_day ON market_facts (day)",
    """
    CREATE TABLE search_facts (
        id BIGINT GENERATED ALWAYS AS IDENTITY,
        day DATE NOT NULL,
        governorate VARCHAR(5),
        words VARCHAR(80) NOT NULL,
        asked INTEGER NOT NULL,
        unmet INTEGER NOT NULL,
        CONSTRAINT pk_search_facts PRIMARY KEY (id),
        CONSTRAINT uq_search_facts_day_governorate_words
            UNIQUE NULLS NOT DISTINCT (day, governorate, words)
    )
    """,
    """
    CREATE TABLE market_groups (
        id BIGINT GENERATED ALWAYS AS IDENTITY,
        month DATE NOT NULL,
        grouping VARCHAR(8) NOT NULL,
        category VARCHAR(20),
        product_id UUID,
        governorate VARCHAR(5),
        area_ar VARCHAR(80),
        area_en VARCHAR(80),
        day DATE,
        offers INTEGER NOT NULL,
        handovers INTEGER NOT NULL,
        quantity BIGINT NOT NULL,
        handed BIGINT NOT NULL,
        priced INTEGER NOT NULL,
        price_total NUMERIC(18, 2) NOT NULL,
        discount_total BIGINT NOT NULL,
        givers INTEGER NOT NULL,
        sellers INTEGER NOT NULL,
        top_offers INTEGER NOT NULL,
        top_handovers INTEGER NOT NULL,
        top_quantity BIGINT NOT NULL,
        top_handed BIGINT NOT NULL,
        top_priced INTEGER NOT NULL,
        CONSTRAINT pk_market_groups PRIMARY KEY (id),
        CONSTRAINT ck_market_groups_grouping
            CHECK (grouping IN ('product', 'category', 'area', 'day')),
        CONSTRAINT fk_market_groups_product_id FOREIGN KEY (product_id) REFERENCES products (id)
    )
    """,
    "CREATE INDEX ix_market_groups_month ON market_groups (month, grouping)",
    """
    CREATE TABLE market_months (
        month DATE NOT NULL,
        closed_at TIMESTAMPTZ NOT NULL,
        CONSTRAINT pk_market_months PRIMARY KEY (month)
    )
    """,
    "ALTER TABLE listings ADD COLUMN fact_written BOOLEAN DEFAULT false NOT NULL",
    "CREATE INDEX ix_listings_no_fact ON listings (pickup_end) WHERE NOT fact_written",
)

_DOWN = (
    "ALTER TABLE listings DROP COLUMN fact_written",
    "DROP TABLE market_months",
    "DROP TABLE market_groups",
    "DROP TABLE search_facts",
    "DROP TABLE market_facts",
)


def upgrade() -> None:
    for statement in _UP:
        op.execute(statement)


def downgrade() -> None:
    for statement in _DOWN:
        op.execute(statement)
