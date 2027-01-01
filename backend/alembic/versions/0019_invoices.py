"""Invoices, and who took which one out (contract, section 27).

Revision ID: 0019_invoices
Revises: 0018_third_place
"""

from __future__ import annotations

from alembic import op

revision = "0019_invoices"
down_revision = "0018_third_place"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN bill_to JSONB")
    op.execute("ALTER TABLE providers ADD COLUMN billing JSONB")
    op.execute("ALTER TABLE providers ADD COLUMN invoice_seq INTEGER NOT NULL DEFAULT 0")
    op.execute("""
        CREATE TABLE invoices (
            id UUID NOT NULL,
            provider_id UUID NOT NULL,
            buyer_id UUID NOT NULL,
            seq INTEGER NOT NULL,
            document VARCHAR(7) NOT NULL,
            code VARCHAR(16) NOT NULL,
            claim_id UUID,
            paid_id UUID,
            total NUMERIC(14, 2) NOT NULL,
            content JSONB NOT NULL,
            issued_at TIMESTAMP WITH TIME ZONE NOT NULL,
            voided_at TIMESTAMP WITH TIME ZONE,
            void_reason VARCHAR(8),
            CONSTRAINT pk_invoices PRIMARY KEY (id),
            CONSTRAINT uq_invoices_provider_id_seq UNIQUE (provider_id, seq),
            CONSTRAINT uq_invoices_code UNIQUE (code),
            CONSTRAINT uq_invoices_claim_id UNIQUE (claim_id),
            CONSTRAINT uq_invoices_paid_id UNIQUE (paid_id),
            CONSTRAINT fk_invoices_provider_id FOREIGN KEY (provider_id)
                REFERENCES providers (id),
            CONSTRAINT fk_invoices_buyer_id FOREIGN KEY (buyer_id) REFERENCES users (id),
            CONSTRAINT fk_invoices_claim_id FOREIGN KEY (claim_id) REFERENCES claims (id),
            CONSTRAINT fk_invoices_paid_id FOREIGN KEY (paid_id) REFERENCES paid_forwards (id),
            CONSTRAINT ck_invoices_document CHECK (document IN ('invoice', 'receipt')),
            CONSTRAINT ck_invoices_void_reason CHECK (void_reason IN ('disputed', 'returned')),
            CONSTRAINT ck_invoices_void CHECK ((voided_at IS NULL) = (void_reason IS NULL)),
            CONSTRAINT ck_invoices_source CHECK ((claim_id IS NULL) <> (paid_id IS NULL)),
            CONSTRAINT ck_invoices_total CHECK (total > 0)
        )
        """)
    op.execute("CREATE INDEX ix_invoices_buyer ON invoices (buyer_id, id DESC)")
    op.execute("CREATE INDEX ix_invoices_provider ON invoices (provider_id, id DESC)")
    op.execute("""
        CREATE TABLE invoice_pulls (
            id UUID NOT NULL,
            invoice_id UUID NOT NULL,
            user_id UUID NOT NULL,
            side VARCHAR(6) NOT NULL,
            lang VARCHAR(2) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT pk_invoice_pulls PRIMARY KEY (id),
            CONSTRAINT fk_invoice_pulls_invoice_id FOREIGN KEY (invoice_id)
                REFERENCES invoices (id),
            CONSTRAINT fk_invoice_pulls_user_id FOREIGN KEY (user_id) REFERENCES users (id),
            CONSTRAINT ck_invoice_pulls_side CHECK (side IN ('seller', 'buyer', 'admin')),
            CONSTRAINT ck_invoice_pulls_lang CHECK (lang IN ('ar', 'en'))
        )
        """)
    op.execute("CREATE INDEX ix_invoice_pulls_invoice ON invoice_pulls (invoice_id, id DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE invoice_pulls")
    op.execute("DROP TABLE invoices")
    op.execute("ALTER TABLE providers DROP COLUMN invoice_seq")
    op.execute("ALTER TABLE providers DROP COLUMN billing")
    op.execute("ALTER TABLE users DROP COLUMN bill_to")
