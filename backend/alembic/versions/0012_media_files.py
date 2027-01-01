"""Pictures in the database, for STORAGE_PROVIDER=database.

Revision ID: 0012_media_files
Revises: 0011_sign_in
"""

from __future__ import annotations

from alembic import op

revision = "0012_media_files"
down_revision = "0011_sign_in"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE media_files (
            name VARCHAR(80) NOT NULL,
            content_type VARCHAR(40) NOT NULL,
            data BYTEA NOT NULL,
            CONSTRAINT pk_media_files PRIMARY KEY (name)
        )
        """)
    # WebP does not get smaller; do not try with every picture.
    op.execute("ALTER TABLE media_files ALTER COLUMN data SET STORAGE EXTERNAL")


def downgrade() -> None:
    op.execute("DROP TABLE media_files")
