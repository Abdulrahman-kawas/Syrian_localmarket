"""Writing to the people behind the service (docs/CONTRACT.md, section 21).

Revision ID: 0015_complaints
Revises: 0014_streets
"""

from __future__ import annotations

from alembic import op

revision = "0015_complaints"
down_revision = "0014_streets"
branch_labels = None
depends_on = None

_KINDS = (
    "'ill', 'smell', 'mould', 'not_as_described', 'not_food', 'wrong_person', 'behaviour',"
    " 'other', 'fake_business', 'disputed_handover', 'giver_absent_repeat', 'late_proof_conflict'"
)


def upgrade() -> None:
    op.execute("ALTER TABLE reports ADD COLUMN contact VARCHAR(120)")
    op.execute("ALTER TABLE reports DROP CONSTRAINT ck_reports_kind")
    op.execute(
        "ALTER TABLE reports ADD CONSTRAINT ck_reports_kind"
        f" CHECK (kind IN ({_KINDS}, 'complaint', 'idea'))"
    )


def downgrade() -> None:
    op.execute("DELETE FROM reports WHERE kind IN ('complaint', 'idea')")
    op.execute("ALTER TABLE reports DROP CONSTRAINT ck_reports_kind")
    op.execute(f"ALTER TABLE reports ADD CONSTRAINT ck_reports_kind CHECK (kind IN ({_KINDS}))")
    op.execute("ALTER TABLE reports DROP COLUMN contact")
