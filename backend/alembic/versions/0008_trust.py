"""Trust numbers, aliases and verification (docs/CONTRACT.md 14.1 to 14.3).

Existing handovers are counted here. Existing businesses get their time to be verified from
the moment this runs. Old custody links and snapshots are not touched: a snapshot without an
alias keeps the digest it always had.

Revision ID: 0008_trust
Revises: 0007_category_index
"""

from __future__ import annotations

from alembic import op

revision = "0008_trust"
down_revision = "0007_category_index"
branch_labels = None
depends_on = None

_REPORT_KINDS = (
    "'ill', 'smell', 'mould', 'not_as_described', 'not_food', 'wrong_person', 'behaviour',"
    " 'other', {new}'disputed_handover', 'giver_absent_repeat', 'late_proof_conflict'"
)

_ONLY_ERASE = """
CREATE OR REPLACE FUNCTION only_erase_contacts() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.phone IS NULL AND NEW.email IS NULL AND NEW.salt IS NULL
       AND (NEW.id, NEW.user_id, NEW.first_name, NEW.last_name,{new} NEW.digest, NEW.created_at)
           IS NOT DISTINCT FROM
           (OLD.id, OLD.user_id, OLD.first_name, OLD.last_name,{old} OLD.digest, OLD.created_at)
    THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'party_snapshots is append-only' USING ERRCODE = 'integrity_constraint_violation';
END $$
"""


def _tiles(columns: str) -> tuple[str, str]:
    """The map counts from this index alone, so it holds whatever the map filters by."""
    return (
        "DROP INDEX ix_listings_tiles",
        "CREATE INDEX ix_listings_tiles ON listings (tile_x, tile_y)"
        f" INCLUDE ({columns}) WHERE status = 'active'",
    )


_UP = (
    "ALTER TABLE users ADD COLUMN alias VARCHAR(30), ADD COLUMN alias_set_at TIMESTAMPTZ,"
    " ADD COLUMN checked_at TIMESTAMPTZ",
    "CREATE INDEX ix_users_alias ON users USING gin (ar_tokens(alias)) WHERE alias IS NOT NULL",
    "ALTER TABLE party_snapshots ADD COLUMN alias VARCHAR(30)",
    _ONLY_ERASE.format(new=" NEW.alias,", old=" OLD.alias,"),
    """
    ALTER TABLE providers
        ADD COLUMN deals_count INTEGER DEFAULT 0 NOT NULL,
        ADD COLUMN people_count INTEGER DEFAULT 0 NOT NULL,
        ADD COLUMN last_deal_at TIMESTAMPTZ,
        ADD COLUMN last_upheld_at TIMESTAMPTZ,
        ADD COLUMN checked_at TIMESTAMPTZ,
        ADD COLUMN verify_from TIMESTAMPTZ,
        ADD COLUMN verify_days SMALLINT,
        ADD COLUMN verify_told SMALLINT
    """,
    "ALTER TABLE listings ADD COLUMN provider_checked BOOLEAN DEFAULT false NOT NULL",
    *_tiles("pickup_end, offer_type, category, provider_checked"),
    "ALTER TABLE claims ADD COLUMN counted BOOLEAN DEFAULT false NOT NULL",
    """
    CREATE TABLE deal_pairs (
        provider_id UUID NOT NULL,
        user_id UUID NOT NULL,
        deals INTEGER NOT NULL,
        last_at TIMESTAMPTZ NOT NULL,
        CONSTRAINT pk_deal_pairs PRIMARY KEY (provider_id, user_id),
        CONSTRAINT fk_deal_pairs_provider_id FOREIGN KEY (provider_id) REFERENCES providers (id),
        CONSTRAINT fk_deal_pairs_user_id FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """,
    "CREATE INDEX ix_deal_pairs_user_id ON deal_pairs (user_id)",
    """
    CREATE TABLE verifications (
        id UUID NOT NULL,
        user_id UUID NOT NULL,
        provider_id UUID,
        register_no VARCHAR(40),
        note VARCHAR(500),
        media_ids UUID[] NOT NULL,
        state VARCHAR(10) NOT NULL,
        reason VARCHAR(500),
        lat DOUBLE PRECISION,
        lng DOUBLE PRECISION,
        submitted_at TIMESTAMPTZ NOT NULL,
        decided_at TIMESTAMPTZ,
        decided_by UUID,
        CONSTRAINT pk_verifications PRIMARY KEY (id),
        CONSTRAINT ck_verifications_state CHECK (state IN ('pending', 'verified', 'rejected')),
        CONSTRAINT fk_verifications_user_id FOREIGN KEY (user_id) REFERENCES users (id),
        CONSTRAINT fk_verifications_provider_id FOREIGN KEY (provider_id) REFERENCES providers (id),
        CONSTRAINT fk_verifications_decided_by FOREIGN KEY (decided_by) REFERENCES users (id)
    )
    """,
    "CREATE UNIQUE INDEX uq_verifications_provider ON verifications (provider_id)"
    " WHERE state = 'pending' AND provider_id IS NOT NULL",
    "CREATE UNIQUE INDEX uq_verifications_person ON verifications (user_id)"
    " WHERE state = 'pending' AND provider_id IS NULL",
    "CREATE INDEX ix_verifications_user ON verifications (user_id, id DESC)",
    "CREATE INDEX ix_verifications_provider ON verifications (provider_id, id DESC)",
    "CREATE INDEX ix_verifications_state ON verifications (state, id DESC)",
    "ALTER TABLE reports DROP CONSTRAINT ck_reports_kind",
    "ALTER TABLE reports ADD CONSTRAINT ck_reports_kind"
    f" CHECK (kind IN ({_REPORT_KINDS.format(new="'fake_business', ")}))",
    # --- What already happened ------------------------------------------------
    """
    UPDATE claims SET counted = true
    WHERE state = 'completed'
      AND CASE WHEN disputed_at IS NULL THEN strength >= 2 ELSE EXISTS (
            SELECT FROM reports r WHERE r.claim_id = claims.id
              AND r.kind = 'disputed_handover' AND r.status = 'dismissed') END
    """,
    """
    INSERT INTO deal_pairs (provider_id, user_id, deals, last_at)
    SELECT provider_id, claimant_id, count(*), max(completed_at)
    FROM claims WHERE counted GROUP BY provider_id, claimant_id
    """,
    """
    UPDATE providers p SET deals_count = d.deals, people_count = d.people, last_deal_at = d.last_at
    FROM (SELECT provider_id, sum(deals) AS deals, count(*) AS people, max(last_at) AS last_at
          FROM deal_pairs GROUP BY provider_id) d
    WHERE d.provider_id = p.id
    """,
    """
    UPDATE providers p SET last_upheld_at = u.at
    FROM (SELECT l.provider_id, r.against_id, max(r.updated_at) AS at
          FROM reports r JOIN listings l ON l.id = r.listing_id
          WHERE r.status = 'resolved' GROUP BY l.provider_id, r.against_id) u
    WHERE u.provider_id = p.id AND u.against_id = p.owner_id
    """,
    "UPDATE providers SET verify_from = now() WHERE kind <> 'individual'",
)

_DOWN = (
    "DELETE FROM reports WHERE kind = 'fake_business'",
    "ALTER TABLE reports DROP CONSTRAINT ck_reports_kind",
    "ALTER TABLE reports ADD CONSTRAINT ck_reports_kind"
    f" CHECK (kind IN ({_REPORT_KINDS.format(new='')}))",
    *_tiles("pickup_end, offer_type, category"),
    "DROP TABLE verifications",
    "DROP TABLE deal_pairs",
    "ALTER TABLE claims DROP COLUMN counted",
    "ALTER TABLE listings DROP COLUMN provider_checked",
    "ALTER TABLE providers DROP COLUMN deals_count, DROP COLUMN people_count,"
    " DROP COLUMN last_deal_at, DROP COLUMN last_upheld_at, DROP COLUMN checked_at,"
    " DROP COLUMN verify_from, DROP COLUMN verify_days, DROP COLUMN verify_told",
    _ONLY_ERASE.format(new="", old=""),
    "ALTER TABLE party_snapshots DROP COLUMN alias",
    "DROP INDEX ix_users_alias",
    "ALTER TABLE users DROP COLUMN alias, DROP COLUMN alias_set_at, DROP COLUMN checked_at",
)


def upgrade() -> None:
    for statement in _UP:
        op.execute(statement)


def downgrade() -> None:
    """Snapshots taken with an alias lose it, and their digests no longer check out."""
    for statement in _DOWN:
        op.execute(statement)
