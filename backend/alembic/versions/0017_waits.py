"""Who is next when a reservation is not collected (docs/CONTRACT.md, section 24).

Revision ID: 0017_waits
Revises: 0016_paid_forward
"""

from __future__ import annotations

from alembic import op

revision = "0017_waits"
down_revision = "0016_paid_forward"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE waits (
            id UUID NOT NULL,
            listing_id UUID NOT NULL,
            user_id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT pk_waits PRIMARY KEY (id),
            CONSTRAINT fk_waits_listing_id_listings
                FOREIGN KEY(listing_id) REFERENCES listings (id),
            CONSTRAINT fk_waits_user_id_users FOREIGN KEY(user_id) REFERENCES users (id)
        )
    """)
    op.execute("CREATE UNIQUE INDEX uq_waits_listing_user ON waits (listing_id, user_id)")
    op.execute("CREATE INDEX ix_waits_user ON waits (user_id, id DESC)")
    op.execute(
        "CREATE INDEX ix_listings_held ON listings (governorate, pickup_end, id)"
        " WHERE status = 'reserved'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_listings_held")
    op.execute("DROP TABLE waits")
