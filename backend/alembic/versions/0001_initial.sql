-- Frozen schema of revision 0001_initial. DO NOT EDIT.
--
-- 0001 used to call Base.metadata.create_all(), so its result changed whenever a
-- model changed and later migrations could not know what they started from. This
-- file is the exact DDL that call produced (pg_dump of a database migrated by the
-- original code), so a fresh database and an existing one now take the same path.
-- tests/test_migrations.py compares both paths.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TYPE admin_action_type AS ENUM (
    'suspend',
    'adjust_reputation',
    'resolve_complaint'
);

CREATE TYPE admin_target_type AS ENUM (
    'user',
    'listing',
    'complaint'
);

CREATE TYPE complaint_status AS ENUM (
    'pending',
    'reviewed',
    'resolved'
);

CREATE TYPE complaint_target_type AS ENUM (
    'seller',
    'listing',
    'review'
);

CREATE TYPE delivery_status AS ENUM (
    'pending',
    'accepted',
    'completed',
    'cancelled'
);

CREATE TYPE device_platform AS ENUM (
    'apns',
    'fcm'
);

CREATE TYPE expiry_class AS ENUM (
    'best_before',
    'use_by'
);

CREATE TYPE product_status AS ENUM (
    'active',
    'sold_out',
    'expired',
    'hidden'
);

CREATE TYPE product_type AS ENUM (
    'regular',
    'market_discount',
    'near_expiry'
);

CREATE TYPE review_status AS ENUM (
    'active',
    'hidden',
    'reported'
);

CREATE TYPE review_target_type AS ENUM (
    'seller',
    'consumer'
);

CREATE TYPE seller_type AS ENUM (
    'shop',
    'factory'
);

CREATE TYPE subscription_tier AS ENUM (
    'consumer',
    'shop',
    'factory'
);

CREATE TYPE transaction_status AS ENUM (
    'pending',
    'confirmed',
    'expired'
);

CREATE TYPE user_role AS ENUM (
    'consumer',
    'seller',
    'admin'
);

CREATE TYPE verification_method AS ENUM (
    'email',
    'whatsapp'
);

CREATE TYPE verification_status AS ENUM (
    'pending',
    'verified',
    'failed'
);

CREATE TABLE admin_actions (
    id uuid NOT NULL,
    admin_id uuid NOT NULL,
    action_type admin_action_type NOT NULL,
    target_id uuid NOT NULL,
    target_type admin_target_type NOT NULL,
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE blocks (
    id uuid NOT NULL,
    blocker_id uuid NOT NULL,
    blocked_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE categories (
    id uuid NOT NULL,
    name_ar character varying(100) NOT NULL,
    name_en character varying(100) NOT NULL,
    slug character varying(100) NOT NULL,
    active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE complaints (
    id uuid NOT NULL,
    reporter_id uuid NOT NULL,
    target_id uuid NOT NULL,
    target_type complaint_target_type NOT NULL,
    listing_id uuid,
    reason text NOT NULL,
    status complaint_status NOT NULL,
    reviewed_by uuid,
    admin_notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE conversations (
    id uuid NOT NULL,
    participant1_id uuid NOT NULL,
    participant2_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE delivery_requests (
    id uuid NOT NULL,
    consumer_id uuid NOT NULL,
    seller_id uuid NOT NULL,
    product_id uuid,
    geo_point geometry(Point,4326) NOT NULL,
    location_description text,
    status delivery_status NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE device_registrations (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    platform device_platform NOT NULL,
    token character varying(500) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE messages (
    id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    sender_id uuid NOT NULL,
    content text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE price_history (
    id uuid NOT NULL,
    product_id uuid NOT NULL,
    original_price numeric(10,2) NOT NULL,
    discounted_price numeric(10,2) NOT NULL,
    changed_by uuid,
    changed_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE product_qr (
    id uuid NOT NULL,
    product_id uuid NOT NULL,
    code character varying(100) NOT NULL,
    image_url text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE products (
    id uuid NOT NULL,
    seller_id uuid NOT NULL,
    type product_type NOT NULL,
    title character varying(200) NOT NULL,
    description text,
    images jsonb DEFAULT '[]'::jsonb NOT NULL,
    original_price numeric(10,2) NOT NULL,
    discounted_price numeric(10,2) NOT NULL,
    currency character varying(3) DEFAULT 'SYP'::character varying NOT NULL,
    expiry_date date,
    expiry_class expiry_class,
    quantity integer NOT NULL,
    status product_status NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE reviews (
    id uuid NOT NULL,
    author_id uuid NOT NULL,
    target_id uuid NOT NULL,
    target_type review_target_type NOT NULL,
    rating integer NOT NULL,
    text text,
    status review_status NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE sellers (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    type seller_type NOT NULL,
    category_id uuid,
    shop_name character varying(100) NOT NULL,
    shop_photo_url character varying(500),
    personal_photo_url character varying(500),
    geo_point geometry(Point,4326) NOT NULL,
    plus_code character varying(20),
    location_description text,
    exterior_photos jsonb DEFAULT '[]'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE subscriptions (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    tier subscription_tier NOT NULL,
    active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE transactions (
    id uuid NOT NULL,
    product_id uuid NOT NULL,
    seller_id uuid NOT NULL,
    consumer_id uuid NOT NULL,
    quantity integer NOT NULL,
    status transaction_status NOT NULL,
    scanned_at timestamp with time zone DEFAULT now() NOT NULL,
    confirmed_at timestamp with time zone
);

CREATE TABLE users (
    id uuid NOT NULL,
    email character varying(255),
    phone character varying(20) NOT NULL,
    whatsapp character varying(20),
    password_hash character varying(255) NOT NULL,
    role user_role NOT NULL,
    verification_method verification_method NOT NULL,
    verification_status verification_status NOT NULL,
    verification_code character varying(10),
    device_id character varying(255),
    ip_last inet,
    reputation_score numeric(3,2) DEFAULT 1.00 NOT NULL,
    is_suspended boolean DEFAULT false NOT NULL,
    last_location geometry(Point,4326),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);

ALTER TABLE admin_actions
    ADD CONSTRAINT admin_actions_pkey PRIMARY KEY (id);

ALTER TABLE blocks
    ADD CONSTRAINT blocks_pkey PRIMARY KEY (id);

ALTER TABLE categories
    ADD CONSTRAINT categories_pkey PRIMARY KEY (id);

ALTER TABLE categories
    ADD CONSTRAINT categories_slug_key UNIQUE (slug);

ALTER TABLE complaints
    ADD CONSTRAINT complaints_pkey PRIMARY KEY (id);

ALTER TABLE conversations
    ADD CONSTRAINT conversations_pkey PRIMARY KEY (id);

ALTER TABLE delivery_requests
    ADD CONSTRAINT delivery_requests_pkey PRIMARY KEY (id);

ALTER TABLE device_registrations
    ADD CONSTRAINT device_registrations_pkey PRIMARY KEY (id);

ALTER TABLE messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);

ALTER TABLE price_history
    ADD CONSTRAINT price_history_pkey PRIMARY KEY (id);

ALTER TABLE product_qr
    ADD CONSTRAINT product_qr_pkey PRIMARY KEY (id);

ALTER TABLE product_qr
    ADD CONSTRAINT product_qr_product_id_key UNIQUE (product_id);

ALTER TABLE products
    ADD CONSTRAINT products_pkey PRIMARY KEY (id);

ALTER TABLE reviews
    ADD CONSTRAINT reviews_pkey PRIMARY KEY (id);

ALTER TABLE sellers
    ADD CONSTRAINT sellers_pkey PRIMARY KEY (id);

ALTER TABLE sellers
    ADD CONSTRAINT sellers_user_id_key UNIQUE (user_id);

ALTER TABLE subscriptions
    ADD CONSTRAINT subscriptions_pkey PRIMARY KEY (id);

ALTER TABLE transactions
    ADD CONSTRAINT transactions_pkey PRIMARY KEY (id);

ALTER TABLE users
    ADD CONSTRAINT users_email_key UNIQUE (email);

ALTER TABLE users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

CREATE INDEX idx_delivery_requests_geo_point ON delivery_requests USING gist (geo_point);

CREATE INDEX idx_sellers_geo_point ON sellers USING gist (geo_point);

CREATE INDEX ix_admin_actions_admin_id ON admin_actions USING btree (admin_id);

CREATE INDEX ix_blocks_blocker_id ON blocks USING btree (blocker_id);

CREATE INDEX ix_complaints_reporter_id ON complaints USING btree (reporter_id);

CREATE INDEX ix_complaints_status ON complaints USING btree (status);

CREATE INDEX ix_conversations_participants ON conversations USING btree (participant1_id, participant2_id);

CREATE INDEX ix_delivery_requests_consumer_id ON delivery_requests USING btree (consumer_id);

CREATE INDEX ix_delivery_requests_seller_id ON delivery_requests USING btree (seller_id);

CREATE INDEX ix_device_registrations_user_id ON device_registrations USING btree (user_id);

CREATE INDEX ix_messages_conversation_id ON messages USING btree (conversation_id);

CREATE INDEX ix_messages_created_at ON messages USING btree (created_at);

CREATE INDEX ix_price_history_product_id ON price_history USING btree (product_id);

CREATE UNIQUE INDEX ix_product_qr_code ON product_qr USING btree (code);

CREATE INDEX ix_products_expiry_date ON products USING btree (expiry_date);

CREATE INDEX ix_products_seller_id ON products USING btree (seller_id);

CREATE INDEX ix_products_status ON products USING btree (status);

CREATE INDEX ix_products_type ON products USING btree (type);

CREATE INDEX ix_reviews_author_id ON reviews USING btree (author_id);

CREATE INDEX ix_reviews_target_id ON reviews USING btree (target_id);

CREATE INDEX ix_sellers_category_id ON sellers USING btree (category_id);

CREATE INDEX ix_subscriptions_user_id ON subscriptions USING btree (user_id);

CREATE INDEX ix_transactions_consumer_id ON transactions USING btree (consumer_id);

CREATE INDEX ix_transactions_product_id ON transactions USING btree (product_id);

CREATE INDEX ix_transactions_seller_id ON transactions USING btree (seller_id);

CREATE INDEX ix_users_phone ON users USING btree (phone);

CREATE INDEX ix_users_role ON users USING btree (role);

CREATE UNIQUE INDEX ux_blocks_pair ON blocks USING btree (blocker_id, blocked_id);

CREATE UNIQUE INDEX ux_conversations_pair ON conversations USING btree (participant1_id, participant2_id);

ALTER TABLE admin_actions
    ADD CONSTRAINT admin_actions_admin_id_fkey FOREIGN KEY (admin_id) REFERENCES users(id);

ALTER TABLE complaints
    ADD CONSTRAINT complaints_listing_id_fkey FOREIGN KEY (listing_id) REFERENCES products(id) ON DELETE SET NULL;

ALTER TABLE complaints
    ADD CONSTRAINT complaints_reporter_id_fkey FOREIGN KEY (reporter_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE complaints
    ADD CONSTRAINT complaints_reviewed_by_fkey FOREIGN KEY (reviewed_by) REFERENCES users(id);

ALTER TABLE conversations
    ADD CONSTRAINT conversations_participant1_id_fkey FOREIGN KEY (participant1_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE conversations
    ADD CONSTRAINT conversations_participant2_id_fkey FOREIGN KEY (participant2_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE delivery_requests
    ADD CONSTRAINT delivery_requests_consumer_id_fkey FOREIGN KEY (consumer_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE delivery_requests
    ADD CONSTRAINT delivery_requests_product_id_fkey FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL;

ALTER TABLE delivery_requests
    ADD CONSTRAINT delivery_requests_seller_id_fkey FOREIGN KEY (seller_id) REFERENCES sellers(id) ON DELETE CASCADE;

ALTER TABLE device_registrations
    ADD CONSTRAINT device_registrations_user_id_fkey FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE messages
    ADD CONSTRAINT messages_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE;

ALTER TABLE messages
    ADD CONSTRAINT messages_sender_id_fkey FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE price_history
    ADD CONSTRAINT price_history_changed_by_fkey FOREIGN KEY (changed_by) REFERENCES users(id);

ALTER TABLE price_history
    ADD CONSTRAINT price_history_product_id_fkey FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE;

ALTER TABLE product_qr
    ADD CONSTRAINT product_qr_product_id_fkey FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE;

ALTER TABLE products
    ADD CONSTRAINT products_seller_id_fkey FOREIGN KEY (seller_id) REFERENCES sellers(id) ON DELETE CASCADE;

ALTER TABLE reviews
    ADD CONSTRAINT reviews_author_id_fkey FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE reviews
    ADD CONSTRAINT reviews_target_id_fkey FOREIGN KEY (target_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE sellers
    ADD CONSTRAINT sellers_category_id_fkey FOREIGN KEY (category_id) REFERENCES categories(id);

ALTER TABLE sellers
    ADD CONSTRAINT sellers_user_id_fkey FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE subscriptions
    ADD CONSTRAINT subscriptions_user_id_fkey FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE transactions
    ADD CONSTRAINT transactions_consumer_id_fkey FOREIGN KEY (consumer_id) REFERENCES users(id) ON DELETE CASCADE;

ALTER TABLE transactions
    ADD CONSTRAINT transactions_product_id_fkey FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE;

ALTER TABLE transactions
    ADD CONSTRAINT transactions_seller_id_fkey FOREIGN KEY (seller_id) REFERENCES sellers(id) ON DELETE CASCADE;
