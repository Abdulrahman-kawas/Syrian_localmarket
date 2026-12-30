"""Delivery to the address of whoever reserved (contract, section 20).

Revision ID: 0013_delivery
Revises: 0012_media_files
"""

from __future__ import annotations

from alembic import op

revision = "0013_delivery"
down_revision = "0012_media_files"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE listings ADD COLUMN delivery JSONB")
    op.execute("ALTER TABLE claims ADD COLUMN delivery JSONB")
    # For the worker, which clears addresses soon after the claim has closed.
    op.execute("CREATE INDEX ix_claims_addresses ON claims (closed_at) WHERE delivery IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX ix_claims_addresses")
    op.execute("ALTER TABLE claims DROP COLUMN delivery")
    op.execute("ALTER TABLE listings DROP COLUMN delivery")
