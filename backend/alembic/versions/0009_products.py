"""The fixed list of products and the names people type (docs/CONTRACT.md 14.4).

Revision ID: 0009_products
Revises: 0008_trust
"""

from __future__ import annotations

from alembic import op

revision = "0009_products"
down_revision = "0008_trust"
branch_labels = None
depends_on = None

_CATEGORIES = (
    "'bread', 'vegetables', 'fruit', 'cooked', 'sweets', 'dairy_eggs', 'meat', 'fish', 'pantry',"
    " 'packaged', 'frozen', 'drinks', 'snacks', 'mixed_box', 'other_food'"
)

_UP = (
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
    f"""
    CREATE TABLE products (
        id UUID NOT NULL,
        name_ar VARCHAR(80) NOT NULL,
        name_en VARCHAR(80) NOT NULL,
        key_ar VARCHAR(200) NOT NULL,
        key_en VARCHAR(200) NOT NULL,
        category VARCHAR(20) NOT NULL,
        unit_label VARCHAR(30),
        active BOOLEAN NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        CONSTRAINT pk_products PRIMARY KEY (id),
        CONSTRAINT uq_products_category_key_ar UNIQUE (category, key_ar),
        CONSTRAINT ck_products_category CHECK (category IN ({_CATEGORIES}))
    )
    """,
    f"""
    CREATE TABLE product_names (
        id UUID NOT NULL,
        key VARCHAR(200) NOT NULL,
        typed VARCHAR(80) NOT NULL,
        category VARCHAR(20) NOT NULL,
        uses INTEGER NOT NULL,
        givers INTEGER NOT NULL,
        first_seen TIMESTAMPTZ NOT NULL,
        last_seen TIMESTAMPTZ NOT NULL,
        state VARCHAR(10) NOT NULL,
        product_id UUID,
        relink BOOLEAN NOT NULL,
        CONSTRAINT pk_product_names PRIMARY KEY (id),
        CONSTRAINT uq_product_names_category_key UNIQUE (category, key),
        CONSTRAINT ck_product_names_category CHECK (category IN ({_CATEGORIES})),
        CONSTRAINT ck_product_names_state CHECK (state IN ('new', 'linked', 'ignored')),
        CONSTRAINT fk_product_names_product_id FOREIGN KEY (product_id) REFERENCES products (id)
    )
    """,
    "CREATE INDEX ix_product_names_state ON product_names (state, uses DESC, id DESC)",
    "CREATE INDEX ix_product_names_product_id ON product_names (product_id)",
    "CREATE INDEX ix_product_names_relink ON product_names (id) WHERE relink",
    """
    ALTER TABLE listings
        ADD COLUMN product_id UUID,
        ADD COLUMN product_chosen BOOLEAN DEFAULT false NOT NULL,
        ADD COLUMN name_id UUID,
        ADD COLUMN title_counted BOOLEAN DEFAULT false NOT NULL,
        ADD CONSTRAINT fk_listings_product_id FOREIGN KEY (product_id) REFERENCES products (id),
        ADD CONSTRAINT fk_listings_name_id FOREIGN KEY (name_id) REFERENCES product_names (id)
    """,
    "CREATE INDEX ix_listings_name ON listings (name_id) WHERE name_id IS NOT NULL",
    "CREATE INDEX ix_listings_uncounted ON listings (id) WHERE NOT title_counted",
)

_DOWN = (
    # The extension stays: something else in the database may use it by now.
    "ALTER TABLE listings DROP COLUMN product_id, DROP COLUMN product_chosen,"
    " DROP COLUMN name_id, DROP COLUMN title_counted",
    "DROP TABLE product_names",
    "DROP TABLE products",
)


def upgrade() -> None:
    for statement in _UP:
        op.execute(statement)


def downgrade() -> None:
    for statement in _DOWN:
        op.execute(statement)
