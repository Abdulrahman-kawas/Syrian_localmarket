-- Schema of revision 0004_marketplace. DO NOT EDIT; add a new revision instead.
--
-- Produced once from app/models and then frozen. tests/test_migrations.py proves that the
-- models still describe the schema the whole chain of migrations builds.

CREATE UNLOGGED TABLE handover_presence (
    claim_id UUID NOT NULL,
    last_seen TIMESTAMP WITH TIME ZONE,
    showing_step INTEGER,
    told_step INTEGER,
    pin_step INTEGER,
    pin_until TIMESTAMP WITH TIME ZONE,
    pin_ready BOOLEAN NOT NULL,
    last_issued_step INTEGER NOT NULL,
    CONSTRAINT pk_handover_presence PRIMARY KEY (claim_id)
);
CREATE INDEX ix_handover_presence_last_seen ON handover_presence (last_seen);

CREATE TABLE jobs (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    kind VARCHAR(30) NOT NULL,
    payload JSONB NOT NULL,
    run_at TIMESTAMP WITH TIME ZONE NOT NULL,
    attempts SMALLINT NOT NULL,
    last_error TEXT,
    dead_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_jobs PRIMARY KEY (id)
);
CREATE INDEX ix_jobs_dead ON jobs (dead_at) WHERE dead_at IS NOT NULL;
CREATE INDEX ix_jobs_due ON jobs (run_at) WHERE dead_at IS NULL;

CREATE TABLE legacy_rows (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    source VARCHAR(40) NOT NULL,
    data JSONB NOT NULL,
    CONSTRAINT pk_legacy_rows PRIMARY KEY (id)
);

CREATE TABLE users (
    id UUID NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    phone VARCHAR(16),
    email VARCHAR(254),
    password_hash VARCHAR(255) NOT NULL,
    locale VARCHAR(2) NOT NULL,
    governorate VARCHAR(5),
    role VARCHAR(10) NOT NULL,
    verified_at TIMESTAMP WITH TIME ZONE,
    phone_verified_at TIMESTAMP WITH TIME ZONE,
    email_verified_at TIMESTAMP WITH TIME ZONE,
    suspended_at TIMESTAMP WITH TIME ZONE,
    deleted_at TIMESTAMP WITH TIME ZONE,
    free_paused_until TIMESTAMP WITH TIME ZONE,
    home_claims_paused_until TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT ck_users_role CHECK (role IN ('user', 'admin')),
    CONSTRAINT ck_users_locale CHECK (locale IN ('ar', 'en'))
);
CREATE UNIQUE INDEX uq_users_email ON users (email) WHERE verified_at IS NOT NULL;
CREATE UNIQUE INDEX uq_users_phone ON users (phone) WHERE verified_at IS NOT NULL;

CREATE TABLE worker_beat (
    id SMALLINT NOT NULL,
    seen_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_worker_beat PRIMARY KEY (id)
);

CREATE TABLE account_codes (
    id UUID NOT NULL,
    user_id UUID NOT NULL,
    purpose VARCHAR(10) NOT NULL,
    channel VARCHAR(10) NOT NULL,
    target VARCHAR(254) NOT NULL,
    attempts SMALLINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    used_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_account_codes PRIMARY KEY (id),
    CONSTRAINT ck_account_codes_channel CHECK (channel IN ('email', 'whatsapp')),
    CONSTRAINT fk_account_codes_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_account_codes_target ON account_codes (target, created_at);
CREATE INDEX ix_account_codes_user ON account_codes (user_id, purpose, created_at);

CREATE TABLE audit (
    id UUID NOT NULL,
    admin_id UUID NOT NULL,
    admin_name VARCHAR(101) NOT NULL,
    action VARCHAR(40) NOT NULL,
    target_type VARCHAR(20) NOT NULL,
    target_id UUID,
    note TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_audit PRIMARY KEY (id),
    CONSTRAINT fk_audit_admin_id FOREIGN KEY(admin_id) REFERENCES users (id)
);
CREATE INDEX ix_audit_target ON audit (target_type, target_id);

CREATE TABLE devices (
    id UUID NOT NULL,
    user_id UUID NOT NULL,
    platform VARCHAR(10) NOT NULL,
    token VARCHAR(500) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_devices PRIMARY KEY (id),
    CONSTRAINT fk_devices_user_id FOREIGN KEY(user_id) REFERENCES users (id),
    CONSTRAINT uq_devices_token UNIQUE (token)
);
CREATE INDEX ix_devices_user_id ON devices (user_id);

CREATE TABLE media (
    id UUID NOT NULL,
    owner_id UUID NOT NULL,
    width SMALLINT NOT NULL,
    height SMALLINT NOT NULL,
    color VARCHAR(7) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_media PRIMARY KEY (id),
    CONSTRAINT fk_media_owner_id FOREIGN KEY(owner_id) REFERENCES users (id)
);
CREATE INDEX ix_media_owner_id ON media (owner_id);

CREATE TABLE notices (
    id UUID NOT NULL,
    user_id UUID NOT NULL,
    type VARCHAR(30) NOT NULL,
    data JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    read_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_notices PRIMARY KEY (id),
    CONSTRAINT fk_notices_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_notices_created_at ON notices (created_at);
CREATE INDEX ix_notices_unread ON notices (user_id) WHERE read_at IS NULL;
CREATE INDEX ix_notices_user ON notices (user_id, id);

CREATE TABLE party_snapshots (
    id UUID NOT NULL,
    user_id UUID NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    phone VARCHAR(16),
    email VARCHAR(254),
    salt BYTEA,
    digest BYTEA NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_party_snapshots PRIMARY KEY (id),
    CONSTRAINT fk_party_snapshots_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_party_snapshots_user ON party_snapshots (user_id, id DESC);

CREATE TABLE sessions (
    id UUID NOT NULL,
    user_id UUID NOT NULL,
    number INTEGER NOT NULL,
    rotated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_sessions PRIMARY KEY (id),
    CONSTRAINT fk_sessions_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_sessions_expires_at ON sessions (expires_at);
CREATE INDEX ix_sessions_user_id ON sessions (user_id);

CREATE TABLE providers (
    id UUID NOT NULL,
    owner_id UUID NOT NULL,
    kind VARCHAR(20) NOT NULL,
    name VARCHAR(80),
    governorate VARCHAR(5) NOT NULL,
    area_ar VARCHAR(80) NOT NULL,
    area_en VARCHAR(80) NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    address_note VARCHAR(300),
    phone VARCHAR(16),
    phone_public BOOLEAN NOT NULL,
    photo_id UUID,
    handovers_count INTEGER NOT NULL,
    suspended_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_providers PRIMARY KEY (id),
    CONSTRAINT ck_providers_kind CHECK (kind IN ('individual', 'restaurant', 'cafe', 'bakery', 'sweets', 'grocery', 'supermarket', 'butcher', 'produce', 'wholesaler', 'warehouse', 'factory', 'farm', 'company', 'hotel', 'event_hall', 'charity', 'other')),
    CONSTRAINT ck_providers_governorate CHECK (governorate IN ('SY-DI', 'SY-RD', 'SY-HL', 'SY-HI', 'SY-HM', 'SY-LA', 'SY-TA', 'SY-ID', 'SY-RA', 'SY-DY', 'SY-HA', 'SY-DR', 'SY-SU', 'SY-QU')),
    CONSTRAINT ck_providers_name CHECK ((kind = 'individual') = (name IS NULL)),
    CONSTRAINT fk_providers_owner_id FOREIGN KEY(owner_id) REFERENCES users (id),
    CONSTRAINT fk_providers_photo_id FOREIGN KEY(photo_id) REFERENCES media (id)
);
CREATE INDEX ix_providers_owner_id ON providers (owner_id);
CREATE UNIQUE INDEX uq_providers_individual ON providers (owner_id) WHERE kind = 'individual';

CREATE TABLE blocks (
    id UUID NOT NULL,
    blocker_id UUID NOT NULL,
    blocked_id UUID NOT NULL,
    provider_id UUID,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_blocks PRIMARY KEY (id),
    CONSTRAINT uq_blocks_blocker_id_blocked_id_provider_id UNIQUE NULLS NOT DISTINCT (blocker_id, blocked_id, provider_id),
    CONSTRAINT fk_blocks_blocker_id FOREIGN KEY(blocker_id) REFERENCES users (id),
    CONSTRAINT fk_blocks_blocked_id FOREIGN KEY(blocked_id) REFERENCES users (id),
    CONSTRAINT fk_blocks_provider_id FOREIGN KEY(provider_id) REFERENCES providers (id)
);
CREATE INDEX ix_blocks_blocked_id ON blocks (blocked_id);
CREATE INDEX ix_blocks_provider_id ON blocks (provider_id);

CREATE TABLE listings (
    id UUID NOT NULL,
    provider_id UUID NOT NULL,
    created_by UUID NOT NULL,
    idempotency_key UUID,
    provider_name VARCHAR(80),
    provider_kind VARCHAR(20) NOT NULL,
    offer_type VARCHAR(4) NOT NULL,
    status VARCHAR(10) NOT NULL,
    title VARCHAR(80) NOT NULL,
    category VARCHAR(20) NOT NULL,
    description VARCHAR(1000),
    storage_note VARCHAR(300),
    contains VARCHAR(10)[] NOT NULL,
    cooked_at TIMESTAMP WITH TIME ZONE,
    media_ids UUID[] NOT NULL,
    price NUMERIC(12, 2),
    original_price NUMERIC(12, 2),
    discount_percent SMALLINT,
    unit_label VARCHAR(30),
    qty_total INTEGER NOT NULL,
    qty_reserved INTEGER NOT NULL,
    qty_handed INTEGER NOT NULL,
    feeds_people SMALLINT,
    max_per_person INTEGER,
    expiry_date DATE,
    expiry_class VARCHAR(11),
    pickup_start TIMESTAMP WITH TIME ZONE NOT NULL,
    pickup_end TIMESTAMP WITH TIME ZONE NOT NULL,
    hold_minutes SMALLINT,
    pickup_place VARCHAR(10) NOT NULL,
    auto_accept BOOLEAN NOT NULL,
    silent_count SMALLINT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    public_lat DOUBLE PRECISION NOT NULL,
    public_lng DOUBLE PRECISION NOT NULL,
    geo geography(POINT,4326) NOT NULL,
    governorate VARCHAR(5) NOT NULL,
    area_ar VARCHAR(80) NOT NULL,
    area_en VARCHAR(80) NOT NULL,
    address_note VARCHAR(300),
    tile_x INTEGER NOT NULL,
    tile_y INTEGER NOT NULL,
    search TSVECTOR GENERATED ALWAYS AS (ar_tokens(((((title)::text || ' '::text) || (COALESCE(provider_name, ''::character varying))::text) || ' '::text) || (COALESCE(description, ''::character varying))::text)) STORED NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_listings PRIMARY KEY (id),
    CONSTRAINT uq_listings_created_by_idempotency_key UNIQUE (created_by, idempotency_key),
    CONSTRAINT ck_listings_offer_type CHECK (offer_type IN ('sale', 'free')),
    CONSTRAINT ck_listings_status CHECK (status IN ('active', 'reserved', 'sold_out', 'paused', 'expired', 'frozen', 'hidden', 'withdrawn')),
    CONSTRAINT ck_listings_category CHECK (category IN ('bread', 'vegetables', 'fruit', 'cooked', 'sweets', 'dairy_eggs', 'meat', 'fish', 'pantry', 'packaged', 'frozen', 'drinks', 'snacks', 'mixed_box', 'other_food')),
    CONSTRAINT ck_listings_expiry_class CHECK (expiry_class IN ('best_before', 'use_by')),
    CONSTRAINT ck_listings_pickup_place CHECK (pickup_place IN ('premises', 'door', 'landmark')),
    CONSTRAINT ck_listings_stock CHECK (qty_reserved >= 0 AND qty_handed >= 0 AND qty_reserved + qty_handed <= qty_total),
    CONSTRAINT ck_listings_price CHECK ((offer_type = 'free') = (price IS NULL) AND (price IS NULL) = (original_price IS NULL)),
    CONSTRAINT ck_listings_expiry CHECK ((expiry_date IS NULL) = (expiry_class IS NULL)),
    CONSTRAINT ck_listings_window CHECK (pickup_end > pickup_start),
    CONSTRAINT fk_listings_provider_id FOREIGN KEY(provider_id) REFERENCES providers (id),
    CONSTRAINT fk_listings_created_by FOREIGN KEY(created_by) REFERENCES users (id)
)
 WITH (fillfactor = 85);
CREATE INDEX ix_listings_due ON listings (pickup_end) WHERE status IN ('active', 'reserved', 'sold_out');
CREATE INDEX ix_listings_ending ON listings (governorate, pickup_end, id) WHERE status = 'active';
CREATE INDEX ix_listings_geo ON listings USING gist (geo) WHERE status = 'active';
CREATE INDEX ix_listings_geo_free ON listings USING gist (geo) WHERE status = 'active' AND offer_type = 'free';
CREATE INDEX ix_listings_newest ON listings (governorate, created_at DESC, id DESC) WHERE status = 'active';
CREATE INDEX ix_listings_provider ON listings (provider_id, id DESC);
CREATE INDEX ix_listings_search ON listings USING gin (search) WHERE status = 'active';

CREATE TABLE provider_members (
    provider_id UUID NOT NULL,
    user_id UUID NOT NULL,
    role VARCHAR(10) NOT NULL,
    added_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_provider_members PRIMARY KEY (provider_id, user_id),
    CONSTRAINT ck_provider_members_role CHECK (role IN ('owner', 'staff')),
    CONSTRAINT fk_provider_members_provider_id FOREIGN KEY(provider_id) REFERENCES providers (id),
    CONSTRAINT fk_provider_members_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_provider_members_user_id ON provider_members (user_id);

CREATE TABLE claims (
    id UUID NOT NULL,
    record_no VARCHAR(11) NOT NULL,
    listing_id UUID NOT NULL,
    provider_id UUID NOT NULL,
    claimant_id UUID NOT NULL,
    idempotency_key UUID,
    device_id UUID,
    is_free BOOLEAN NOT NULL,
    unit_no SMALLINT,
    quantity INTEGER NOT NULL,
    total_price NUMERIC(14, 2),
    state VARCHAR(14) NOT NULL,
    end_reason VARCHAR(20),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    accept_by TIMESTAMP WITH TIME ZONE,
    accepted_at TIMESTAMP WITH TIME ZONE,
    hold_expires_at TIMESTAMP WITH TIME ZONE,
    due_at TIMESTAMP WITH TIME ZONE,
    closed_at TIMESTAMP WITH TIME ZONE,
    no_show_excused BOOLEAN NOT NULL,
    cancelled_by UUID,
    receiver_phone_shared BOOLEAN NOT NULL,
    giver_phone_of UUID,
    tap_used BOOLEAN NOT NULL,
    type_fails SMALLINT NOT NULL,
    code_fails SMALLINT NOT NULL,
    code_locked_until TIMESTAMP WITH TIME ZONE,
    method VARCHAR(11),
    strength SMALLINT,
    by_delegate BOOLEAN,
    occurred_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    handed_by UUID,
    distance_m INTEGER,
    confirm_side VARCHAR(8),
    confirm_by TIMESTAMP WITH TIME ZONE,
    confirmed_at TIMESTAMP WITH TIME ZONE,
    disputed_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_claims PRIMARY KEY (id),
    CONSTRAINT uq_claims_claimant_id_idempotency_key UNIQUE (claimant_id, idempotency_key),
    CONSTRAINT ck_claims_state CHECK (state IN ('awaiting_giver', 'reserved', 'completed', 'cancelled', 'expired')),
    CONSTRAINT ck_claims_end_reason CHECK (end_reason IN ('receiver_cancelled', 'giver_cancelled', 'giver_declined', 'giver_silent', 'receiver_no_show', 'giver_absent', 'listing_withdrawn', 'safety_freeze', 'admin_cancelled', 'displaced_by_proof')),
    CONSTRAINT ck_claims_method CHECK (method IN ('qr', 'live_tap', 'live_type', 'pickup_code', 'attest', 'legacy')),
    CONSTRAINT ck_claims_unit CHECK (NOT (is_free AND state IN ('awaiting_giver', 'reserved', 'completed')) OR (unit_no IS NOT NULL AND quantity = 1)),
    CONSTRAINT ck_claims_quantity CHECK (quantity > 0),
    CONSTRAINT ck_claims_completed CHECK (state <> 'completed' OR (completed_at IS NOT NULL AND method IS NOT NULL AND strength IS NOT NULL)),
    CONSTRAINT uq_claims_record_no UNIQUE (record_no),
    CONSTRAINT fk_claims_listing_id FOREIGN KEY(listing_id) REFERENCES listings (id),
    CONSTRAINT fk_claims_provider_id FOREIGN KEY(provider_id) REFERENCES providers (id),
    CONSTRAINT fk_claims_claimant_id FOREIGN KEY(claimant_id) REFERENCES users (id),
    CONSTRAINT fk_claims_cancelled_by FOREIGN KEY(cancelled_by) REFERENCES users (id),
    CONSTRAINT fk_claims_giver_phone_of FOREIGN KEY(giver_phone_of) REFERENCES users (id),
    CONSTRAINT fk_claims_handed_by FOREIGN KEY(handed_by) REFERENCES users (id)
);
CREATE INDEX ix_claims_claimant ON claims (claimant_id, created_at DESC);
CREATE INDEX ix_claims_completed ON claims (completed_at) WHERE state = 'completed';
CREATE INDEX ix_claims_due ON claims (due_at) WHERE state IN ('awaiting_giver', 'reserved');
CREATE INDEX ix_claims_handed_by ON claims (handed_by);
CREATE INDEX ix_claims_listing ON claims (listing_id, id);
CREATE INDEX ix_claims_live ON claims (claimant_id) WHERE state IN ('awaiting_giver', 'reserved');
CREATE INDEX ix_claims_provider ON claims (provider_id, created_at DESC);
CREATE INDEX ix_claims_provider_live ON claims (provider_id) WHERE state IN ('awaiting_giver', 'reserved');
CREATE INDEX ix_claims_unanswered ON claims (provider_id) WHERE confirm_side IS NOT NULL;
CREATE UNIQUE INDEX uq_claims_one_free ON claims (claimant_id) WHERE is_free AND state IN ('awaiting_giver', 'reserved');
CREATE UNIQUE INDEX uq_claims_person_listing ON claims (claimant_id, listing_id) WHERE is_free AND state IN ('awaiting_giver', 'reserved', 'completed');
CREATE UNIQUE INDEX uq_claims_unit ON claims (listing_id, unit_no) WHERE is_free AND state IN ('awaiting_giver', 'reserved', 'completed');

CREATE TABLE conversations (
    id UUID NOT NULL,
    listing_id UUID NOT NULL,
    provider_id UUID NOT NULL,
    receiver_id UUID NOT NULL,
    claim_id UUID,
    last_message VARCHAR(1000),
    last_message_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_conversations PRIMARY KEY (id),
    CONSTRAINT uq_conversations_listing_id_receiver_id UNIQUE (listing_id, receiver_id),
    CONSTRAINT fk_conversations_listing_id FOREIGN KEY(listing_id) REFERENCES listings (id),
    CONSTRAINT fk_conversations_provider_id FOREIGN KEY(provider_id) REFERENCES providers (id),
    CONSTRAINT fk_conversations_receiver_id FOREIGN KEY(receiver_id) REFERENCES users (id),
    CONSTRAINT fk_conversations_claim_id FOREIGN KEY(claim_id) REFERENCES claims (id)
);
CREATE INDEX ix_conversations_claim_id ON conversations (claim_id);
CREATE INDEX ix_conversations_provider ON conversations (provider_id, last_message_at DESC);
CREATE INDEX ix_conversations_receiver ON conversations (receiver_id, last_message_at DESC);

CREATE TABLE custody_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    listing_id UUID NOT NULL,
    seq INTEGER NOT NULL,
    event VARCHAR(20) NOT NULL,
    claim_id UUID,
    provider_id UUID NOT NULL,
    actor_id UUID,
    giver_id UUID,
    receiver_id UUID,
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL,
    recorded_at TIMESTAMP WITH TIME ZONE NOT NULL,
    body TEXT NOT NULL,
    hash BYTEA NOT NULL,
    CONSTRAINT pk_custody_events PRIMARY KEY (id),
    CONSTRAINT uq_custody_events_listing_id_seq UNIQUE (listing_id, seq),
    CONSTRAINT fk_custody_events_listing_id FOREIGN KEY(listing_id) REFERENCES listings (id),
    CONSTRAINT fk_custody_events_claim_id FOREIGN KEY(claim_id) REFERENCES claims (id),
    CONSTRAINT fk_custody_events_provider_id FOREIGN KEY(provider_id) REFERENCES providers (id),
    CONSTRAINT fk_custody_events_actor_id FOREIGN KEY(actor_id) REFERENCES users (id),
    CONSTRAINT fk_custody_events_giver_id FOREIGN KEY(giver_id) REFERENCES users (id),
    CONSTRAINT fk_custody_events_receiver_id FOREIGN KEY(receiver_id) REFERENCES users (id)
);
CREATE INDEX ix_custody_events_actor ON custody_events (actor_id, id DESC);
CREATE INDEX ix_custody_events_claim ON custody_events (claim_id, id);
CREATE INDEX ix_custody_events_giver ON custody_events (giver_id, id DESC);
CREATE INDEX ix_custody_events_provider ON custody_events (provider_id, id DESC);
CREATE INDEX ix_custody_events_receiver ON custody_events (receiver_id, id DESC);

CREATE TABLE handover_events (
    user_id UUID NOT NULL,
    client_event_id UUID NOT NULL,
    claim_id UUID NOT NULL,
    result VARCHAR(20) NOT NULL,
    code VARCHAR(30),
    details JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_handover_events PRIMARY KEY (user_id, client_event_id),
    CONSTRAINT fk_handover_events_user_id FOREIGN KEY(user_id) REFERENCES users (id),
    CONSTRAINT fk_handover_events_claim_id FOREIGN KEY(claim_id) REFERENCES claims (id)
);
CREATE INDEX ix_handover_events_claim_id ON handover_events (claim_id);

CREATE TABLE reports (
    id UUID NOT NULL,
    kind VARCHAR(20) NOT NULL,
    status VARCHAR(10) NOT NULL,
    reporter_id UUID,
    claim_id UUID,
    listing_id UUID,
    against_id UUID,
    note TEXT,
    media_ids UUID[] NOT NULL,
    admin_note TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_reports PRIMARY KEY (id),
    CONSTRAINT ck_reports_kind CHECK (kind IN ('ill', 'smell', 'mould', 'not_as_described', 'not_food', 'wrong_person', 'behaviour', 'other', 'disputed_handover', 'giver_absent_repeat', 'late_proof_conflict')),
    CONSTRAINT ck_reports_status CHECK (status IN ('open', 'reviewing', 'resolved', 'dismissed')),
    CONSTRAINT fk_reports_reporter_id FOREIGN KEY(reporter_id) REFERENCES users (id),
    CONSTRAINT fk_reports_claim_id FOREIGN KEY(claim_id) REFERENCES claims (id),
    CONSTRAINT fk_reports_listing_id FOREIGN KEY(listing_id) REFERENCES listings (id),
    CONSTRAINT fk_reports_against_id FOREIGN KEY(against_id) REFERENCES users (id)
);
CREATE INDEX ix_reports_against_id ON reports (against_id);
CREATE INDEX ix_reports_claim_id ON reports (claim_id);
CREATE INDEX ix_reports_listing_id ON reports (listing_id);
CREATE INDEX ix_reports_reporter_id ON reports (reporter_id);
CREATE INDEX ix_reports_status ON reports (status, id DESC);

CREATE TABLE conversation_reads (
    conversation_id UUID NOT NULL,
    user_id UUID NOT NULL,
    read_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_conversation_reads PRIMARY KEY (conversation_id, user_id),
    CONSTRAINT fk_conversation_reads_conversation_id FOREIGN KEY(conversation_id) REFERENCES conversations (id),
    CONSTRAINT fk_conversation_reads_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_conversation_reads_user_id ON conversation_reads (user_id);

CREATE TABLE messages (
    id UUID NOT NULL,
    conversation_id UUID NOT NULL,
    client_id UUID NOT NULL,
    sender_id UUID NOT NULL,
    from_giver BOOLEAN NOT NULL,
    content VARCHAR(1000) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_messages PRIMARY KEY (id),
    CONSTRAINT uq_messages_sender_id_client_id UNIQUE (sender_id, client_id),
    CONSTRAINT fk_messages_conversation_id FOREIGN KEY(conversation_id) REFERENCES conversations (id),
    CONSTRAINT fk_messages_sender_id FOREIGN KEY(sender_id) REFERENCES users (id)
);
CREATE INDEX ix_messages_conversation ON messages (conversation_id, id DESC);

-- The custody chain only ever grows. Erasing contact details is the single change allowed
-- to a snapshot: phone, e-mail and salt may become null, nothing else may move.
CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'integrity_constraint_violation';
END $$;

CREATE FUNCTION only_erase_contacts() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.phone IS NULL AND NEW.email IS NULL AND NEW.salt IS NULL
       AND (NEW.id, NEW.user_id, NEW.first_name, NEW.last_name, NEW.digest, NEW.created_at)
           IS NOT DISTINCT FROM
           (OLD.id, OLD.user_id, OLD.first_name, OLD.last_name, OLD.digest, OLD.created_at)
    THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'party_snapshots is append-only' USING ERRCODE = 'integrity_constraint_violation';
END $$;

CREATE TRIGGER custody_events_append_only BEFORE UPDATE OR DELETE ON custody_events
    FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER custody_events_no_truncate BEFORE TRUNCATE ON custody_events
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
CREATE TRIGGER party_snapshots_only_erase BEFORE UPDATE ON party_snapshots
    FOR EACH ROW EXECUTE FUNCTION only_erase_contacts();
CREATE TRIGGER party_snapshots_no_delete BEFORE DELETE ON party_snapshots
    FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER party_snapshots_no_truncate BEFORE TRUNCATE ON party_snapshots
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
