"""Portions one person pays for and another takes (docs/CONTRACT.md, section 23).

Revision ID: 0016_paid_forward
Revises: 0015_complaints
"""

from __future__ import annotations

from alembic import op

revision = "0016_paid_forward"
down_revision = "0015_complaints"
branch_labels = None
depends_on = None

_CATEGORIES = (
    "'bread', 'vegetables', 'fruit', 'cooked', 'sweets', 'dairy_eggs', 'meat', 'fish',"
    " 'pantry', 'packaged', 'frozen', 'drinks', 'snacks', 'mixed_box', 'other_food'"
)


def upgrade() -> None:
    op.execute("ALTER TABLE providers ADD COLUMN pay_to JSONB")
    op.execute("ALTER TABLE listings ADD COLUMN paid_forward BOOLEAN DEFAULT false NOT NULL")
    op.execute(f"""
        CREATE TABLE paid_forwards (
            id UUID NOT NULL,
            provider_id UUID NOT NULL,
            payer_id UUID NOT NULL,
            idempotency_key UUID NOT NULL,
            listing_id UUID,
            title VARCHAR(80) NOT NULL,
            category VARCHAR(20) NOT NULL,
            quantity INTEGER NOT NULL,
            amount NUMERIC(12, 2),
            note VARCHAR(300),
            state VARCHAR(10) NOT NULL,
            end_reason VARCHAR(10),
            sent_way VARCHAR(10),
            sent_ref VARCHAR(60),
            gift_id UUID,
            taken_before INTEGER DEFAULT 0 NOT NULL,
            told_left BOOLEAN DEFAULT false NOT NULL,
            confirmed_by UUID,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            received_at TIMESTAMP WITH TIME ZONE,
            closed_at TIMESTAMP WITH TIME ZONE,
            due_at TIMESTAMP WITH TIME ZONE,
            CONSTRAINT pk_paid_forwards PRIMARY KEY (id),
            CONSTRAINT uq_paid_forwards_payer_id_idempotency_key
                UNIQUE (payer_id, idempotency_key),
            CONSTRAINT uq_paid_forwards_gift_id UNIQUE (gift_id),
            CONSTRAINT fk_paid_forwards_provider_id FOREIGN KEY (provider_id)
                REFERENCES providers (id),
            CONSTRAINT fk_paid_forwards_payer_id FOREIGN KEY (payer_id) REFERENCES users (id),
            CONSTRAINT fk_paid_forwards_listing_id FOREIGN KEY (listing_id)
                REFERENCES listings (id),
            CONSTRAINT fk_paid_forwards_gift_id FOREIGN KEY (gift_id) REFERENCES listings (id),
            CONSTRAINT fk_paid_forwards_confirmed_by FOREIGN KEY (confirmed_by)
                REFERENCES users (id),
            CONSTRAINT ck_paid_forwards_category CHECK (category IN ({_CATEGORIES})),
            CONSTRAINT ck_paid_forwards_state
                CHECK (state IN ('asked', 'agreed', 'sent', 'received', 'closed')),
            CONSTRAINT ck_paid_forwards_end_reason
                CHECK (end_reason IN ('declined', 'cancelled', 'lapsed', 'returned')),
            CONSTRAINT ck_paid_forwards_sent_way
                CHECK (sent_way IN ('hand', 'sham_cash', 'bank', 'other')),
            CONSTRAINT ck_paid_forwards_quantity CHECK (quantity BETWEEN 1 AND 100),
            CONSTRAINT ck_paid_forwards_amount CHECK (amount > 0),
            CONSTRAINT ck_paid_forwards_taken CHECK (taken_before BETWEEN 0 AND quantity),
            CONSTRAINT ck_paid_forwards_end
                CHECK ((state = 'closed') = (end_reason IS NOT NULL)),
            CONSTRAINT ck_paid_forwards_priced
                CHECK (state IN ('asked', 'closed') OR amount IS NOT NULL),
            CONSTRAINT ck_paid_forwards_gift
                CHECK ((state = 'received') <= (gift_id IS NOT NULL))
        )
        """)
    op.execute("CREATE INDEX ix_paid_forwards_payer ON paid_forwards (payer_id, id DESC)")
    op.execute("CREATE INDEX ix_paid_forwards_provider ON paid_forwards (provider_id, id DESC)")
    op.execute(
        "CREATE INDEX ix_paid_forwards_due ON paid_forwards (due_at) WHERE due_at IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP TABLE paid_forwards")
    op.execute("ALTER TABLE listings DROP COLUMN paid_forward")
    op.execute("ALTER TABLE providers DROP COLUMN pay_to")
