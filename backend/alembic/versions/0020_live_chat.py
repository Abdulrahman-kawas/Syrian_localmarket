"""Messages that arrive at once, and a chat that can be closed (contract, section 28).

Revision ID: 0020_live_chat
Revises: 0019_invoices
"""

from __future__ import annotations

from alembic import op

revision = "0020_live_chat"
down_revision = "0019_invoices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN chat_open BOOLEAN NOT NULL DEFAULT true")
    op.execute("ALTER TABLE providers ADD COLUMN chat_open BOOLEAN NOT NULL DEFAULT true")
    op.execute("""
        CREATE UNLOGGED TABLE online (
            user_id UUID NOT NULL,
            server UUID NOT NULL,
            until TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT pk_online PRIMARY KEY (user_id, server)
        )
    """)
    op.execute("CREATE INDEX ix_online_server ON online (server)")


def downgrade() -> None:
    op.execute("DROP TABLE online")
    op.execute("ALTER TABLE providers DROP COLUMN chat_open")
    op.execute("ALTER TABLE users DROP COLUMN chat_open")
