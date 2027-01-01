"""Shops somebody likes, and how they hear of a new offer there (contract, section 29).

Revision ID: 0021_shop_alerts
Revises: 0020_live_chat
"""

from __future__ import annotations

from alembic import op

revision = "0021_shop_alerts"
down_revision = "0020_live_chat"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE follows (
            user_id UUID NOT NULL CONSTRAINT fk_follows_user_id_users REFERENCES users (id),
            provider_id UUID NOT NULL
                CONSTRAINT fk_follows_provider_id_providers REFERENCES providers (id),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT pk_follows PRIMARY KEY (user_id, provider_id)
        )
    """)
    op.execute("CREATE INDEX ix_follows_provider ON follows (provider_id, user_id)")
    op.execute("""
        CREATE TABLE alert_settings (
            user_id UUID NOT NULL CONSTRAINT pk_alert_settings PRIMARY KEY
                CONSTRAINT fk_alert_settings_user_id_users REFERENCES users (id),
            is_on BOOLEAN NOT NULL,
            km SMALLINT NOT NULL,
            lat DOUBLE PRECISION,
            lng DOUBLE PRECISION,
            CONSTRAINT ck_alert_settings_km CHECK (km BETWEEN 1 AND 40),
            CONSTRAINT ck_alert_settings_point CHECK ((lat IS NULL) = (lng IS NULL))
        )
    """)
    op.execute("""
        CREATE TABLE shop_news (
            provider_id UUID NOT NULL CONSTRAINT pk_shop_news PRIMARY KEY
                CONSTRAINT fk_shop_news_provider_id_providers REFERENCES providers (id),
            listing_ids UUID[] NOT NULL,
            due_at TIMESTAMP WITH TIME ZONE,
            told_at TIMESTAMP WITH TIME ZONE
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE shop_news")
    op.execute("DROP TABLE alert_settings")
    op.execute("DROP TABLE follows")
