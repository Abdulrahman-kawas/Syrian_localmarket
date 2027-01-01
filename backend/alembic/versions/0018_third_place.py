"""Kept and handed over by somebody else; what one portion is (contract, sections 25 and 26).

Revision ID: 0018_third_place
Revises: 0017_waits
"""

from __future__ import annotations

from alembic import op

revision = "0018_third_place"
down_revision = "0017_waits"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE listings ADD COLUMN keeper JSONB")
    op.execute("ALTER TABLE listings ADD COLUMN contact_phone VARCHAR(16)")
    op.execute(
        "CREATE INDEX ix_listings_numbers ON listings (pickup_end)"
        " WHERE keeper IS NOT NULL OR contact_phone IS NOT NULL"
    )
    op.execute("ALTER TABLE paid_forwards ADD COLUMN unit_label VARCHAR(30)")
    op.execute("ALTER TABLE listings DROP CONSTRAINT ck_listings_pickup_place")
    op.execute(
        "ALTER TABLE listings ADD CONSTRAINT ck_listings_pickup_place"
        " CHECK (pickup_place IN ('premises', 'door', 'landmark', 'third'))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_listings_numbers")
    op.execute(
        "UPDATE listings SET pickup_place = CASE WHEN provider_kind = 'individual'"
        " THEN 'landmark' ELSE 'premises' END WHERE pickup_place = 'third'"
    )
    op.execute("ALTER TABLE listings DROP CONSTRAINT ck_listings_pickup_place")
    op.execute(
        "ALTER TABLE listings ADD CONSTRAINT ck_listings_pickup_place"
        " CHECK (pickup_place IN ('premises', 'door', 'landmark'))"
    )
    op.execute("ALTER TABLE paid_forwards DROP COLUMN unit_label")
    op.execute("ALTER TABLE listings DROP COLUMN contact_phone")
    op.execute("ALTER TABLE listings DROP COLUMN keeper")
