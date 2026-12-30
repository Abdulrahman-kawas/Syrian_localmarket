-- Schema dump of a database created by the ORIGINAL 0001 (live create_all) + 0002,
-- commit fd2a68f. It stands for every installation that already exists. Never edit.
CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA public;
CREATE TYPE public.admin_action_type AS ENUM (
    'suspend',
    'adjust_reputation',
    'resolve_complaint'
);
CREATE TYPE public.admin_target_type AS ENUM (
    'user',
    'listing',
    'complaint'
);
CREATE TYPE public.complaint_status AS ENUM (
    'pending',
    'reviewed',
    'resolved'
);
CREATE TYPE public.complaint_target_type AS ENUM (
    'seller',
    'listing',
    'review'
);
CREATE TYPE public.delivery_status AS ENUM (
    'pending',
    'accepted',
    'completed',
    'cancelled'
);
CREATE TYPE public.device_platform AS ENUM (
    'apns',
    'fcm'
);
CREATE TYPE public.expiry_class AS ENUM (
    'best_before',
    'use_by'
);
CREATE TYPE public.product_status AS ENUM (
    'active',
    'sold_out',
    'expired',
    'hidden'
);
CREATE TYPE public.product_type AS ENUM (
    'regular',
    'market_discount',
    'near_expiry'
);
CREATE TYPE public.review_status AS ENUM (
    'active',
    'hidden',
    'reported'
);
CREATE TYPE public.review_target_type AS ENUM (
    'seller',
    'consumer'
);
CREATE TYPE public.seller_type AS ENUM (
    'shop',
    'factory'
);
CREATE TYPE public.subscription_tier AS ENUM (
    'consumer',
    'shop',
    'factory'
);
CREATE TYPE public.transaction_status AS ENUM (
    'pending',
    'confirmed',
    'expired'
);
CREATE TYPE public.user_role AS ENUM (
    'consumer',
    'seller',
    'admin'
);
CREATE TYPE public.verification_method AS ENUM (
    'email',
    'whatsapp'
);
CREATE TYPE public.verification_status AS ENUM (
    'pending',
    'verified',
    'failed'
);
CREATE TABLE public.admin_actions (
    id uuid NOT NULL,
    admin_id uuid NOT NULL,
    action_type public.admin_action_type NOT NULL,
    target_id uuid NOT NULL,
    target_type public.admin_target_type NOT NULL,
    notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);
CREATE TABLE public.blocks (
    id uuid NOT NULL,
    blocker_id uuid NOT NULL,
    blocked_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.categories (
    id uuid NOT NULL,
    name_ar character varying(100) NOT NULL,
    name_en character varying(100) NOT NULL,
    slug character varying(100) NOT NULL,
    active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.complaints (
    id uuid NOT NULL,
    reporter_id uuid NOT NULL,
    target_id uuid NOT NULL,
    target_type public.complaint_target_type NOT NULL,
    listing_id uuid,
    reason text NOT NULL,
    status public.complaint_status NOT NULL,
    reviewed_by uuid,
    admin_notes text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.conversations (
    id uuid NOT NULL,
    participant1_id uuid NOT NULL,
    participant2_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.delivery_requests (
    id uuid NOT NULL,
    consumer_id uuid NOT NULL,
    seller_id uuid NOT NULL,
    product_id uuid,
    geo_point public.geometry(Point,4326) NOT NULL,
    location_description text,
    status public.delivery_status NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.device_registrations (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    platform public.device_platform NOT NULL,
    token character varying(500) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.messages (
    id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    sender_id uuid NOT NULL,
    content text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.price_history (
    id uuid NOT NULL,
    product_id uuid NOT NULL,
    original_price numeric(10,2) NOT NULL,
    discounted_price numeric(10,2) NOT NULL,
    changed_by uuid,
    changed_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.product_qr (
    id uuid NOT NULL,
    product_id uuid NOT NULL,
    code character varying(100) NOT NULL,
    image_url text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.products (
    id uuid NOT NULL,
    seller_id uuid NOT NULL,
    type public.product_type NOT NULL,
    title character varying(200) NOT NULL,
    description text,
    images jsonb DEFAULT '[]'::jsonb NOT NULL,
    original_price numeric(10,2) NOT NULL,
    discounted_price numeric(10,2) NOT NULL,
    currency character varying(3) DEFAULT 'SYP'::character varying NOT NULL,
    expiry_date date,
    expiry_class public.expiry_class,
    quantity integer NOT NULL,
    status public.product_status NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.reviews (
    id uuid NOT NULL,
    author_id uuid NOT NULL,
    target_id uuid NOT NULL,
    target_type public.review_target_type NOT NULL,
    rating integer NOT NULL,
    text text,
    status public.review_status NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.sellers (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    type public.seller_type NOT NULL,
    category_id uuid,
    shop_name character varying(100) NOT NULL,
    shop_photo_url character varying(500),
    personal_photo_url character varying(500),
    geo_point public.geometry(Point,4326) NOT NULL,
    plus_code character varying(20),
    location_description text,
    exterior_photos jsonb DEFAULT '[]'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.subscriptions (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    tier public.subscription_tier NOT NULL,
    active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);
CREATE TABLE public.transactions (
    id uuid NOT NULL,
    product_id uuid NOT NULL,
    seller_id uuid NOT NULL,
    consumer_id uuid NOT NULL,
    quantity integer NOT NULL,
    status public.transaction_status NOT NULL,
    scanned_at timestamp with time zone DEFAULT now() NOT NULL,
    confirmed_at timestamp with time zone
);
CREATE TABLE public.users (
    id uuid NOT NULL,
    email character varying(255),
    phone character varying(20) NOT NULL,
    whatsapp character varying(20),
    password_hash character varying(255) NOT NULL,
    role public.user_role NOT NULL,
    verification_method public.verification_method NOT NULL,
    verification_status public.verification_status NOT NULL,
    verification_code character varying(10),
    device_id character varying(255),
    ip_last inet,
    reputation_score numeric(3,2) DEFAULT 1.00 NOT NULL,
    is_suspended boolean DEFAULT false NOT NULL,
    last_location public.geometry(Point,4326),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);
ALTER TABLE ONLY public.admin_actions
    ADD CONSTRAINT admin_actions_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);
ALTER TABLE ONLY public.blocks
    ADD CONSTRAINT blocks_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.categories
    ADD CONSTRAINT categories_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.categories
    ADD CONSTRAINT categories_slug_key UNIQUE (slug);
ALTER TABLE ONLY public.complaints
    ADD CONSTRAINT complaints_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.delivery_requests
    ADD CONSTRAINT delivery_requests_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.device_registrations
    ADD CONSTRAINT device_registrations_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.price_history
    ADD CONSTRAINT price_history_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.product_qr
    ADD CONSTRAINT product_qr_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.product_qr
    ADD CONSTRAINT product_qr_product_id_key UNIQUE (product_id);
ALTER TABLE ONLY public.products
    ADD CONSTRAINT products_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.reviews
    ADD CONSTRAINT reviews_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.sellers
    ADD CONSTRAINT sellers_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.sellers
    ADD CONSTRAINT sellers_user_id_key UNIQUE (user_id);
ALTER TABLE ONLY public.subscriptions
    ADD CONSTRAINT subscriptions_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);
ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);
CREATE INDEX idx_delivery_requests_geo_point ON public.delivery_requests USING gist (geo_point);
CREATE INDEX idx_sellers_geo_point ON public.sellers USING gist (geo_point);
CREATE INDEX idx_users_last_location ON public.users USING gist (last_location);
CREATE INDEX ix_admin_actions_admin_id ON public.admin_actions USING btree (admin_id);
CREATE INDEX ix_blocks_blocker_id ON public.blocks USING btree (blocker_id);
CREATE INDEX ix_complaints_reporter_id ON public.complaints USING btree (reporter_id);
CREATE INDEX ix_complaints_status ON public.complaints USING btree (status);
CREATE INDEX ix_conversations_participants ON public.conversations USING btree (participant1_id, participant2_id);
CREATE INDEX ix_delivery_requests_consumer_id ON public.delivery_requests USING btree (consumer_id);
CREATE INDEX ix_delivery_requests_seller_id ON public.delivery_requests USING btree (seller_id);
CREATE INDEX ix_device_registrations_user_id ON public.device_registrations USING btree (user_id);
CREATE INDEX ix_messages_conversation_id ON public.messages USING btree (conversation_id);
CREATE INDEX ix_messages_created_at ON public.messages USING btree (created_at);
CREATE INDEX ix_price_history_product_id ON public.price_history USING btree (product_id);
CREATE UNIQUE INDEX ix_product_qr_code ON public.product_qr USING btree (code);
CREATE INDEX ix_products_expiry_date ON public.products USING btree (expiry_date);
CREATE INDEX ix_products_seller_id ON public.products USING btree (seller_id);
CREATE INDEX ix_products_status ON public.products USING btree (status);
CREATE INDEX ix_products_type ON public.products USING btree (type);
CREATE INDEX ix_reviews_author_id ON public.reviews USING btree (author_id);
CREATE INDEX ix_reviews_target_id ON public.reviews USING btree (target_id);
CREATE INDEX ix_sellers_category_id ON public.sellers USING btree (category_id);
CREATE INDEX ix_subscriptions_user_id ON public.subscriptions USING btree (user_id);
CREATE INDEX ix_transactions_consumer_id ON public.transactions USING btree (consumer_id);
CREATE INDEX ix_transactions_product_id ON public.transactions USING btree (product_id);
CREATE INDEX ix_transactions_seller_id ON public.transactions USING btree (seller_id);
CREATE INDEX ix_users_phone ON public.users USING btree (phone);
CREATE INDEX ix_users_role ON public.users USING btree (role);
CREATE UNIQUE INDEX ux_blocks_pair ON public.blocks USING btree (blocker_id, blocked_id);
CREATE UNIQUE INDEX ux_conversations_pair ON public.conversations USING btree (participant1_id, participant2_id);
ALTER TABLE ONLY public.admin_actions
    ADD CONSTRAINT admin_actions_admin_id_fkey FOREIGN KEY (admin_id) REFERENCES public.users(id);
ALTER TABLE ONLY public.complaints
    ADD CONSTRAINT complaints_listing_id_fkey FOREIGN KEY (listing_id) REFERENCES public.products(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.complaints
    ADD CONSTRAINT complaints_reporter_id_fkey FOREIGN KEY (reporter_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.complaints
    ADD CONSTRAINT complaints_reviewed_by_fkey FOREIGN KEY (reviewed_by) REFERENCES public.users(id);
ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_participant1_id_fkey FOREIGN KEY (participant1_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_participant2_id_fkey FOREIGN KEY (participant2_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.delivery_requests
    ADD CONSTRAINT delivery_requests_consumer_id_fkey FOREIGN KEY (consumer_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.delivery_requests
    ADD CONSTRAINT delivery_requests_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.products(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.delivery_requests
    ADD CONSTRAINT delivery_requests_seller_id_fkey FOREIGN KEY (seller_id) REFERENCES public.sellers(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.device_registrations
    ADD CONSTRAINT device_registrations_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_sender_id_fkey FOREIGN KEY (sender_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.price_history
    ADD CONSTRAINT price_history_changed_by_fkey FOREIGN KEY (changed_by) REFERENCES public.users(id);
ALTER TABLE ONLY public.price_history
    ADD CONSTRAINT price_history_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.products(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.product_qr
    ADD CONSTRAINT product_qr_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.products(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.products
    ADD CONSTRAINT products_seller_id_fkey FOREIGN KEY (seller_id) REFERENCES public.sellers(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.reviews
    ADD CONSTRAINT reviews_author_id_fkey FOREIGN KEY (author_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.reviews
    ADD CONSTRAINT reviews_target_id_fkey FOREIGN KEY (target_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.sellers
    ADD CONSTRAINT sellers_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.categories(id);
ALTER TABLE ONLY public.sellers
    ADD CONSTRAINT sellers_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.subscriptions
    ADD CONSTRAINT subscriptions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_consumer_id_fkey FOREIGN KEY (consumer_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.products(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_seller_id_fkey FOREIGN KEY (seller_id) REFERENCES public.sellers(id) ON DELETE CASCADE;
INSERT INTO public.alembic_version VALUES ('0002_user_location');
