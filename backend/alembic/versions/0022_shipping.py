"""Shipping companies, and what is on its way with them (contract, section 31).

Revision ID: 0022_shipping
Revises: 0021_shop_alerts
"""

from __future__ import annotations

from alembic import op

revision = "0022_shipping"
down_revision = "0021_shop_alerts"
branch_labels = None
depends_on = None

_REASONS = (
    "'receiver_cancelled', 'giver_cancelled', 'giver_declined', 'giver_silent',"
    " 'receiver_no_show', 'giver_absent', 'listing_withdrawn', 'safety_freeze',"
    " 'admin_cancelled', 'displaced_by_proof'"
)
_LIVE = "is_free AND state IN ('awaiting_giver', 'reserved')"


def _reasons(listed: str) -> None:
    op.execute("ALTER TABLE claims DROP CONSTRAINT ck_claims_end_reason")
    op.execute(
        f"ALTER TABLE claims ADD CONSTRAINT ck_claims_end_reason CHECK (end_reason IN ({listed}))"
    )


def _one_free(where: str) -> None:
    op.execute("DROP INDEX uq_claims_one_free")
    op.execute(f"CREATE UNIQUE INDEX uq_claims_one_free ON claims (claimant_id) WHERE {where}")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE carriers (
            id UUID NOT NULL CONSTRAINT pk_carriers PRIMARY KEY,
            name_ar VARCHAR(60) NOT NULL,
            name_en VARCHAR(60) NOT NULL,
            phone VARCHAR(16),
            governorates VARCHAR(5)[] NOT NULL,
            days SMALLINT NOT NULL,
            to_door BOOLEAN NOT NULL,
            collects BOOLEAN NOT NULL,
            cold BOOLEAN NOT NULL,
            fee_same NUMERIC(12, 2),
            fee_other NUMERIC(12, 2),
            is_on BOOLEAN NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_carriers_days CHECK (days BETWEEN 1 AND 14),
            CONSTRAINT ck_carriers_governorates CHECK (cardinality(governorates) > 0)
        )
    """)
    op.execute("ALTER TABLE listings ADD COLUMN carriers UUID[] NOT NULL DEFAULT '{}'")
    op.execute(
        "ALTER TABLE claims ADD COLUMN carrier_id UUID"
        " CONSTRAINT fk_claims_carrier_id_carriers REFERENCES carriers (id)"
    )
    op.execute("ALTER TABLE claims ADD COLUMN sent_at TIMESTAMP WITH TIME ZONE")
    op.execute("ALTER TABLE claims ADD COLUMN sent_ref VARCHAR(40)")
    op.execute(
        "ALTER TABLE claims ADD CONSTRAINT ck_claims_sent"
        " CHECK (sent_at IS NULL OR carrier_id IS NOT NULL)"
    )
    op.execute("CREATE INDEX ix_claims_carrier ON claims (carrier_id) WHERE carrier_id IS NOT NULL")
    _reasons(_REASONS + ", 'not_sent', 'returned'")
    _one_free(f"{_LIVE} AND sent_at IS NULL")


def downgrade() -> None:
    # What is on its way was given to a company: for the version before, that is handed over
    # on the word of the giver.
    op.execute("""
        UPDATE claims SET state = 'completed', method = 'attest', strength = 1,
            completed_at = sent_at, occurred_at = sent_at, closed_at = sent_at, due_at = NULL
        WHERE sent_at IS NOT NULL AND state IN ('awaiting_giver', 'reserved')
    """)
    op.execute("UPDATE claims SET end_reason = 'giver_silent' WHERE end_reason = 'not_sent'")
    op.execute("UPDATE claims SET end_reason = 'giver_cancelled' WHERE end_reason = 'returned'")
    _one_free(_LIVE)
    _reasons(_REASONS)
    op.execute("DROP INDEX ix_claims_carrier")
    op.execute("ALTER TABLE claims DROP CONSTRAINT ck_claims_sent")
    op.execute("ALTER TABLE claims DROP COLUMN sent_ref")
    op.execute("ALTER TABLE claims DROP COLUMN sent_at")
    op.execute("ALTER TABLE claims DROP COLUMN carrier_id")
    op.execute("ALTER TABLE listings DROP COLUMN carriers")
    op.execute("DROP TABLE carriers")
