"""initial schema with PostGIS (frozen SQL, never derived from the live models)

Revision ID: 0001_initial
Revises:
Create Date: 2026-07-12
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

_TABLES = (
    "admin_actions",
    "blocks",
    "complaints",
    "delivery_requests",
    "device_registrations",
    "messages",
    "conversations",
    "price_history",
    "product_qr",
    "reviews",
    "subscriptions",
    "transactions",
    "products",
    "sellers",
    "categories",
    "users",
)
_ENUMS = (
    "admin_action_type",
    "admin_target_type",
    "complaint_status",
    "complaint_target_type",
    "delivery_status",
    "device_platform",
    "expiry_class",
    "product_status",
    "product_type",
    "review_status",
    "review_target_type",
    "seller_type",
    "subscription_tier",
    "transaction_status",
    "user_role",
    "verification_method",
    "verification_status",
)


def upgrade() -> None:
    ddl = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    # Raw driver execution: the file is plain DDL and must not be scanned for binds.
    op.get_bind().exec_driver_sql(ddl)


def downgrade() -> None:
    op.execute(f"DROP TABLE IF EXISTS {', '.join(_TABLES)}")
    for name in _ENUMS:
        op.execute(f"DROP TYPE IF EXISTS {name}")
