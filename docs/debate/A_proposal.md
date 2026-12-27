# Proposal A: Systems Architect

Spine: **one Postgres is the only source of truth. Every promise the owner made is a database constraint, not application etiquette. Every query has a cost ceiling that does not grow with the country.** Everything here is something I will build. **[M]** = measured here today, **[S]** = web source, listed at the end, **[A]** = assumption.

## 1. Data model

**Who can give.** Any verified account can give and can claim; the consumer/seller split goes away. A giver identity is a `provider`. A household gets a `kind='individual'` provider automatically on its first listing. Businesses create one provider per branch and add staff, because "who gave" must be a person, not a shared shop login.

**One table, two offers.** `offer_type` is `sale` or `free`. A free listing is exactly one meal for exactly one person, by CHECK and by unique index. A kitchen with 12 meals sends `copies: 12`, which creates 12 listings sharing a `batch_id`. The rule stays absolute and nobody types twelve forms.

**Nothing is hard-deleted.** Deleting a listing sets `withdrawn`. Deleting an account blanks the row and keeps it. Foreign keys on handover data are RESTRICT, never CASCADE.

**Privacy is in the schema.** `geo` is what search and map see: exact for businesses, snapped to a ~150 m grid for individuals. `pickup_geo` and phone numbers are returned only to someone holding a live claim. Distance is computed from `geo`, so nobody can triangulate a home.

```sql
-- users (altered)
phone text NULL, phone_e164 text, phone_verified_at timestamptz, email_verified_at timestamptz,
display_name text NOT NULL, locale text DEFAULT 'ar', governorate text REFERENCES governorates,
role text CHECK (role IN ('user','admin')), deleted_at timestamptz, free_blocked_until timestamptz
CREATE UNIQUE INDEX ux_users_phone ON users(phone_e164) WHERE phone_verified_at IS NOT NULL AND deleted_at IS NULL;
CREATE UNIQUE INDEX ux_users_email ON users(lower(email)) WHERE email_verified_at IS NOT NULL AND deleted_at IS NULL;
-- unique only once VERIFIED: nobody can squat on a number they do not own

providers (sellers renamed): id, owner_user_id, name, kind CHECK IN ('individual','restaurant','cafe','bakery',
  'sweets','grocery','supermarket','butcher','produce','wholesaler','warehouse','factory','farm','company','hotel',
  'event_hall','charity','other'), pickup_geo geography(Point), geo geography(Point), governorate, address_note,
  photo_media_id, phone_public bool DEFAULT false, status CHECK IN ('active','suspended'), closed_at
  UNIQUE (owner_user_id) WHERE kind='individual'
provider_members(provider_id, user_id, role CHECK IN ('owner','staff'), added_at, removed_at, PK(provider_id,user_id))

CREATE TABLE listings (                       -- products renamed + reshaped
  id uuid PRIMARY KEY,                        -- UUIDv7 made in the app (time-ordered, compact index)
  provider_id uuid NOT NULL REFERENCES providers ON DELETE RESTRICT,
  created_by uuid NOT NULL REFERENCES users ON DELETE RESTRICT, batch_id uuid,
  offer_type text NOT NULL CHECK (offer_type IN ('sale','free')),
  category_id uuid REFERENCES categories, governorate text NOT NULL,
  provider_name text NOT NULL, provider_kind text NOT NULL,    -- denormalised: a card needs no join
  title text NOT NULL, description text, storage_note text, allergens text[], feeds_people smallint,
  original_price numeric(12,2), price numeric(12,2), currency text DEFAULT 'SYP',
  qty_total int NOT NULL, qty_reserved int NOT NULL DEFAULT 0, qty_handed int NOT NULL DEFAULT 0,
  status text NOT NULL CHECK (status IN ('active','reserved','sold_out','expired','hidden','withdrawn')),
  expiry_date date, expiry_class text, pickup_start timestamptz NOT NULL, pickup_end timestamptz NOT NULL,
  hold_minutes smallint NOT NULL CHECK (hold_minutes BETWEEN 30 AND 1440),   -- default 60 free, 180 sale
  pickup_geo geography(Point) NOT NULL,
  geo geography(Point) NOT NULL,              -- public point + <1 m offset derived from id => unique distances
  tile_x int NOT NULL, tile_y int NOT NULL,   -- web-mercator z18 tile, for clustering
  media jsonb NOT NULL DEFAULT '[]',
  search tsvector GENERATED ALWAYS AS (ar_tsv(title||' '||provider_name)) STORED,
  created_at timestamptz, updated_at timestamptz, closed_at timestamptz,
  CHECK (qty_reserved>=0 AND qty_handed>=0 AND qty_reserved+qty_handed<=qty_total),   -- overselling is impossible
  CHECK ((offer_type='free' AND qty_total=1 AND price IS NULL) OR (offer_type='sale' AND price>0)),
  CHECK (pickup_end > pickup_start)
) WITH (fillfactor=85);
CREATE INDEX lx_geo_live ON listings USING gist(geo) WHERE status='active';
CREATE INDEX lx_geo_free ON listings USING gist(geo) WHERE status='active' AND offer_type='free';
CREATE INDEX lx_soon ON listings(governorate, pickup_end, id) WHERE status='active';
CREATE INDEX lx_new  ON listings(governorate, created_at DESC, id DESC) WHERE status='active';
CREATE INDEX lx_search ON listings USING gin(search) WHERE status='active';
CREATE INDEX lx_tile ON listings(tile_x, tile_y) INCLUDE (offer_type) WHERE status='active';
CREATE INDEX lx_provider ON listings(provider_id, created_at DESC);

CREATE TABLE claims (
  id uuid PRIMARY KEY, listing_id uuid NOT NULL REFERENCES listings ON DELETE RESTRICT,
  provider_id uuid NOT NULL REFERENCES providers ON DELETE RESTRICT,
  claimant_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
  is_free boolean NOT NULL, quantity int NOT NULL CHECK (quantity>0),
  state text NOT NULL CHECK (state IN ('reserved','completed','cancelled','expired')),
  hold_expires_at timestamptz NOT NULL, idempotency_key uuid NOT NULL,
  cancelled_by text, cancel_reason text, completed_at timestamptz, handed_by uuid REFERENCES users,
  proof_method text, proof_strength smallint, disputed_at timestamptz,
  proof_failures smallint DEFAULT 0, tap_disabled bool DEFAULT false, proof_locked_until timestamptz,
  created_at timestamptz, UNIQUE (claimant_id, idempotency_key));
CREATE UNIQUE INDEX ux_free_one_winner ON claims(listing_id)  WHERE is_free AND state IN ('reserved','completed');
CREATE UNIQUE INDEX ux_one_free_hold   ON claims(claimant_id) WHERE is_free AND state='reserved';   -- fairness
CREATE UNIQUE INDEX ux_one_live        ON claims(claimant_id, listing_id) WHERE state='reserved';
CREATE INDEX ix_claims_due      ON claims(hold_expires_at) WHERE state='reserved';
CREATE INDEX ix_claims_provider ON claims(provider_id, state, created_at DESC);
CREATE INDEX ix_claims_claimant ON claims(claimant_id, created_at DESC);

CREATE TABLE handover_sessions (              -- live number; the number itself is never stored
  id uuid PRIMARY KEY, claim_id uuid NOT NULL REFERENCES claims ON DELETE RESTRICT,
  generated_by uuid NOT NULL REFERENCES users, responder_side text CHECK (responder_side IN ('giver','receiver')),
  expires_at timestamptz NOT NULL, grid_issued_at timestamptz, wrong_count smallint DEFAULT 0,
  outcome text, closed_at timestamptz);
CREATE UNIQUE INDEX ux_session_open ON handover_sessions(claim_id) WHERE closed_at IS NULL;

CREATE TABLE custody_events (                 -- append-only, NO foreign keys: it outlives everything
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, listing_id uuid NOT NULL, claim_id uuid, seq int NOT NULL,
  event_type text NOT NULL,   -- published|reserved|cancelled|expired|handed_over|attested|counter_confirmed|disputed|late_proof_conflict
  giver_user_id uuid, receiver_user_id uuid, actor_user_id uuid, provider_id uuid,
  method text, strength smallint, occurred_at timestamptz, recorded_at timestamptz NOT NULL DEFAULT now(),
  body text NOT NULL,         -- canonical JSON: item, qty, price, expiry, photo hashes, party snapshot ids + HMACs, distance_m
  prev_hash bytea NOT NULL, hash bytea NOT NULL,        -- sha256(prev_hash || body)
  UNIQUE (listing_id, seq));                            -- plus indexes on giver_user_id, receiver_user_id, claim_id
-- BEFORE UPDATE/DELETE/TRUNCATE triggers raise; the app role has only INSERT and SELECT
party_snapshots(id, user_id, display_name, phone_e164, email, valid_from)  -- new row whenever name/phone/email changes
custody_anchors(id, up_to_event_id, root_hash, signature, stored_at_url, created_at)
media(id, owner_id, status, sha256, width, height, thumbhash, created_at)
sessions(id, user_id, refresh_hash, device_name, expires_at, revoked_at)
verification_codes(id, user_id, channel, code_hmac, expires_at, attempts, consumed_at)
rate_counters(key, window_start, hits, PK(key,window_start))    -- UNLOGGED
jobs(id, kind, payload, run_at, attempts, locked_until, dedupe_key UNIQUE, state, last_error)
governorates(code 'SY-DI'.., name_ar, name_en, geom)  countries(code, name_ar, name_en, geom)
```

**Tamper evidence.** Each listing has its own hash chain. The listing row is already locked when an event is written, so the chain adds no new lock. A chain alone cannot expose a database owner who rewrites everything, so each hour the worker signs a root over all new hashes and stores it outside the database. Contact details live in `party_snapshots`; the chain holds only their HMACs. Contacts can therefore be purged on a configurable schedule without breaking the chain.

## 2. Claim and handover

| From → to | Who | When | Effect |
|---|---|---|---|
| – → reserved | receiver, online | listing active, inside window | `qty_reserved += q` |
| reserved → completed | either side, with a proof | before hold expiry + 10 min grace | reserved → handed |
| reserved → cancelled | receiver, giver (reason required), admin | any time | stock returns |
| reserved → expired | system | hold expiry + 10 min | stock returns, counts as a no-show |
| expired → completed | late sync of an offline **QR** proof | `occurred_at` ≤ expiry + 10 min, synced within 72 h | see below |
| completed | terminal | dispute allowed for 48 h | flag and event, never a rewrite |

The hold is `least(greatest(now(), pickup_start) + hold_minutes, pickup_end)`. Limits: one live free hold per person, three live claims in total, and three no-shows in 30 days pause free claims for 7 days. A person cannot claim from a provider they belong to.

**Two winners are impossible twice over**: by the atomic update and by `ux_free_one_winner`. The claim is one statement and one round trip:

```sql
WITH l AS (UPDATE listings SET qty_reserved = qty_reserved + :q,
    status = CASE WHEN qty_total-qty_reserved-qty_handed-:q = 0 THEN 'reserved' ELSE status END
  WHERE id=:id AND status='active' AND pickup_end>now() AND qty_total-qty_reserved-qty_handed >= :q
  RETURNING id, provider_id, offer_type, pickup_start, pickup_end, hold_minutes)
INSERT INTO claims (...) SELECT ... FROM l RETURNING *;          -- zero rows => 409 ALREADY_TAKEN
-- Every other transition, always in this lock order (listing, then claim, then custody):
SELECT 1 FROM listings WHERE id=:listing FOR UPDATE;
UPDATE claims SET state=:to WHERE id=:claim AND state='reserved' RETURNING quantity;   -- zero rows => lost the race
UPDATE listings SET qty_reserved=qty_reserved-:q, qty_handed=qty_handed+:handed, status=... WHERE id=:listing;
INSERT INTO custody_events ...;   INSERT INTO jobs ...;   COMMIT;
```

**[M]** 64 processes hitting the same listing at once, 50 free and 50 sale listings: winners equalled stock every time, 0 oversold; p95 8 ms free, 41 ms sale. **[M]** 32 processes randomly claiming, completing, cancelling and expiring for 20 s (6,276 transitions): 0 deadlocks, 0 double winners, 0 counters out of step with claims, 0 broken chain links; UPDATE, DELETE and TRUNCATE on custody rows were all refused.

Correctness does not depend on the worker: if a claim finds nothing free, it first expires overdue holds on that listing and retries once. The app sends an `Idempotency-Key`, so a retry on a bad connection returns the same claim instead of "already taken" by yourself.

### Proof methods (Requirement 11)

Before any proof, both people are fixed: the claim names the receiver's account, and the giver must be a logged-in member of that provider. A proof shows they met; it never decides who they are.

| Method | Generated by | Done by | Works when | Proves | Strength |
|---|---|---|---|---|---|
| `qr` | receiver's phone (signed at claim time, cached) | giver scans | **both phones offline** | giver's phone held the receiver's token | 3 |
| `live_tap` | either side; default giver | other side taps 1 of 9 | both online, no camera | both accounts acted within 120 s | 3 |
| `live_type` | either side; default giver | other side types 4 digits | both online, no camera | same | 3 |
| `pickup_code` | server, 6 digits, given at claim | giver types it | receiver's phone dead, or no camera and offline | receiver disclosed their secret | 2 |
| `attest` | nobody | either side presses "handed over" / "received" | one phone dead, code forgotten | one person's word; 2 once the other confirms | 1 |

**Live number.** The giver opens the named person's claim and presses "show number". A 4-digit number appears for 120 s, and a new one cancels the old. The receiver's phone shows nine numbers: tap the matching one, or type it.

- *Blind tapping:* the grid exists only after the other side opened a session for this exact claim. One tap per session. The first wrong tap burns the number, warns the generator's screen and disables tapping for this claim, leaving typing. Worst case is therefore 1 in 9, once per claim. After success the generator sees the name with a "not this person" button, which opens a dispute.
- *Decoys* differ in at least two digits, are never digit swaps, and are identical on refetch. Re-randomised decoys would leak the answer by comparing two grids. **[M]** the right number was evenly spread over all nine positions in 20,000 grids.
- *Blind typing:* 3 tries per session, 6 per claim, about 1 in 1,500. Then live numbers lock for 15 minutes while QR and pickup code still work. At most 5 sessions per claim per 10 minutes.
- *Storage:* no code is stored. Number, grid and pickup code are derived as `HMAC-SHA256(PROOF_PEPPER, id ‖ purpose)`, compared in constant time. A stolen database contains no codes.

**Pickup code**: 5 wrong tries lock it for 15 minutes, 10 disable it for that claim.

**Offline.** The QR carries claim, listing, quantity and times, signed with Ed25519: 146 characters, QR version 8 **[M]**. The giver's app verifies it with a cached public key, stores it, and syncs later. A code typed offline is marked "waiting for verification", because the app cannot check it. **Claiming itself is never offline**: that is how you promise one meal to two people.

**Late proof, honestly.** A handed over at 19:50 offline; at 20:10 B claims the released meal; the giver syncs at 23:00. A's signed proof wins: B's hold is cancelled with a notice and A completes. If B was already completed, both stand as events and an admin gets `late_proof_conflict`. Only a signed QR can displace a newer hold; a late code or attest counts only if the item is still free. The grace period makes this rare.

**Attest** closes the claim, asks the other person to confirm, and stays strength 1 if they never answer.

## 3. Search and "near me"

**[M]** 1M listings (300k live), 100k sellers clustered on the 14 governorates, Postgres 16 / PostGIS 3.4, 4 cores, 128 MB shared buffers, data on the same machine. "Current" is the SQL the repo's ORM really emits.

| Query | Current | Proposed |
|---|---|---|
| Damascus nearest, full request via `search_products` (page + count) | **1,168 ms** | – |
| Same point, page SQL only, 1 client | 366 ms (tuned settings) | **0.55 ms** |
| Page SQL only, 16 clients, Damascus | 8.7 req/s, 1,844 ms | **7,571 req/s, 2.1 ms** |
| Random points countrywide, p50 / p95 | 142 / 373 ms + count 120 / 274 | **0.5 / 0.7 ms** |
| Free + category, p95 | – | 1.6 ms |
| Arabic text + nearest, p95 | – | 1.9 ms |
| Best discount among 1,000 nearest, p95 | – | 5.1 ms |
| Map clusters, city viewport, p95 | – | 11 ms |
| **10M listings, 3M live** (slim copy of the table): nearest p50 / p95 | not run | **0.6 / 1.3 ms**; page after 1,000 rows p95 3.3 ms |

These are database times; network and JSON come on top.

```sql
SELECT * FROM (
  SELECT <card columns>, geo <-> :pt AS d FROM listings
  WHERE status='active' AND geo <-> :pt > :after_d        -- keyset cursor is one float
  ORDER BY geo <-> :pt LIMIT 5000) z                      -- cost ceiling
WHERE pickup_end > now() AND <category / kind / text filters> LIMIT 21;
```

Four rules make it work. The first two are where the experiment proved my own first draft wrong (first-run times, default settings):
1. **No `ST_DWithin`.** Adding it made the planner drop the nearest-neighbour index (132 ms). The API marks rows beyond the radius instead, so a quiet town sees "nearest is 38 km away", not an empty screen.
2. **No `, id` tiebreak.** The textbook keyset form scanned the table (158 ms; 390 ms on a deep page). The sub-metre offset makes distances unique, so distance alone is the cursor.
3. **A 5,000-row budget.** A search with no local match stops at 13 ms warm. Only then does text search fall back to the GIN index (99 ms for a word on 30,000 live rows).
4. **Partial indexes on live rows only.** History costs disk, not latency.

No totals; `has_more` comes from the 21st row. "Ending soon" and "newest" are plain B-tree scans per governorate (0.2 ms).

**Arabic.** `ar_norm()` strips tashkeel and tatweel, unifies أإآ→ا, ى→ي, ة→ه, ؤ→و, ئ→ي and Persian ک/ی, and converts ٠-٩. `ar_tsv()` also indexes each word without وال/بال/ال. Prefix token search finds two-letter foods such as رز, which trigram indexes cannot.

**Clusters.** The server snaps the viewport to tiles and groups on `tile_x >> n`. From zoom 16 it returns single listings (max 200). Snapped viewports repeat, so responses cache for 30 s. Whole Syria costs 68 ms at 300k live, 533 ms at 3M **[M]**; section 4 says when to precompute.

## 4. Growth

**Background work: replace Azure Functions with `python -m app.worker`**, same image, same database. A 15-minute cloud timer cannot run a 60-minute hold. Jobs are written in the same transaction as the claim, taken with `FOR UPDATE SKIP LOCKED`, retried with backoff, then parked as `dead` with an alert. At 3 a.m. the runbook is "restart it": holds still expire correctly, only pushes are late.

**Caching:** HTTP headers first (config, categories, clusters), then a 30 s in-process cache. Never for claims.

**Rate limits:** login, code and claim counters live in Postgres, so they hold across instances without Redis. Keys are account and phone first, IP second with a generous limit, because mobile carriers put many people behind one IP **[A]**. Client IP is the Nth entry from the right of `X-Forwarded-For`, set by `TRUSTED_PROXY_HOPS`.

**Images:** the app shrinks to 1280 px before upload. The server decodes in a thread pool behind a semaphore, rejects above 24 MP before decoding, drops metadata, and writes immutable WebP at 240, 640 and 1280 px plus a thumbhash. Listings store media ids, never foreign URLs.

**Proximity alerts:** at most the 200 nearest opted-in people per listing, once per 4 h each.

| Trigger | Add |
|---|---|
| Launch | 1 API, 1 worker, Postgres with point-in-time backup and a monthly restore drill |
| DB connections above 60% | PgBouncer, transaction mode (psycopg2 is compatible) |
| Counters above ~200/s, or many API instances | `REDIS_URL` (adapter ships now, server later) |
| Country cluster query above 150 ms (~700k live) | `map_cells` table refreshed every 30 s by the worker |
| DB CPU above 60% | read replica for feed and map only |
| `messages` or `custody_events` above 100M rows | attach the old table as first partition, then monthly |

Nothing is partitioned at launch: 10M listings is about 6 GB of table (601 MB per million **[M]**), and claims need table-wide unique indexes.

## 5. Providers, keys, coverage

One interface per capability, chosen by `*_PROVIDER`; `GET /config` tells the app what is on. Default is always free and local.

**Base map:** OpenStreetMap vector tiles for Syria only, extracted once and hosted by us as static `z/x/y` files, drawn with MapLibre. No key, no per-view bill. Not a single PMTiles file: MapLibre supports those but without caching or offline packs **[S]**, which is wrong for weak networks. I could not download tiles from here **[A]**.

**Coverage:** `/geo/coverage` tests the point against country and governorate polygons in our own database, with a 5 km border tolerance. Natural Earth (public domain) has all 14 governorates with ISO codes and Arabic names; I downloaded and checked it **[M]**. Its outlines are coarse: fine for coverage, not for artwork. Outside `SUPPORTED_COUNTRIES` the answer is `supported:false` with the country's name in both languages; browsing still works from a chosen governorate.

**Currency:** Syria dropped two zeros in January 2026 **[S]**; prices are stored in new pounds and `/config` carries `legacy_factor: 100`, so the app can show both and prevent hundredfold mistakes.

```ini
# F = free, P = paid, T = free tier then paid  (prices from memory [A], check before buying)
# CORE — production refuses to start if any is missing, default or "*"
APP_ENV= DATABASE_URL= JWT_SECRET_KEY= PROOF_PEPPER= (PROOF_PEPPER_PREVIOUS= optional) QR_SIGNING_KEY= ANCHOR_SIGNING_KEY=
ALLOWED_HOSTS= CORS_ORIGINS= TRUSTED_PROXY_HOPS=1 PUBLIC_WEB_URL= SUPPORTED_COUNTRIES=SY APP_TIMEZONE=Asia/Damascus
CUSTODY_CONTACT_DAYS=            # empty = keep; value decided by the owner
REDIS_URL=                       # F   none: Postgres counters
# MAPS      none: our tiles, else list view plus governorate outlines
MAP_PROVIDER=selfhosted|maptiler|google|none  MAP_STYLE_URL=  MAP_TILES_URL=(F)
MAPTILER_API_KEY=(T)  GOOGLE_MAPS_API_KEY=(P, server)  GOOGLE_MAPS_ANDROID_KEY=  GOOGLE_MAPS_IOS_KEY=(P)
# GEOCODING none: built-in gazetteer of Syrian places in Postgres
GEOCODER_PROVIDER=builtin|nominatim|maptiler|google  NOMINATIM_URL=(F self-hosted)
# ROUTING   none: straight-line distance + open the phone's own navigation app
ROUTING_PROVIDER=none|osrm|openrouteservice|google  OSRM_URL=(F)  OPENROUTESERVICE_API_KEY=(T)
# AI        none: button hidden; always a suggestion, never blocks publishing
AI_PROVIDER=none|anthropic|openai|gemini|azure_openai|ollama  AI_MODEL=  AI_TIMEOUT_SECONDS=8  AI_DAILY_LIMIT_PER_USER=20
ANTHROPIC_API_KEY=(P) OPENAI_API_KEY=(P) GEMINI_API_KEY=(T) AZURE_OPENAI_ENDPOINT= AZURE_OPENAI_API_KEY=(P) OLLAMA_URL=(F)
# PUSH      none: in-app inbox + polling while a claim is open
PUSH_PROVIDER=none|expo|fcm|azure_nh  EXPO_ACCESS_TOKEN=(F)  FCM_SERVICE_ACCOUNT_JSON=(F)
APNS_KEY_ID= APNS_TEAM_ID= APNS_PRIVATE_KEY=(P, Apple account)  AZURE_NOTIFICATION_HUBS_CONNECTION_STRING= ..._HUB_NAME=(T)
# EMAIL     none: development prints codes; production needs email or WhatsApp
EMAIL_PROVIDER=none|smtp|resend|acs  EMAIL_FROM=  SMTP_HOST= SMTP_PORT= SMTP_USER= SMTP_PASSWORD=(F/T)
RESEND_API_KEY=(T)  ACS_CONNECTION_STRING=(P)
# WHATSAPP  none: codes go by email
WHATSAPP_PROVIDER=none|meta|acs  WHATSAPP_PHONE_NUMBER_ID= WHATSAPP_ACCESS_TOKEN= WHATSAPP_TEMPLATE_OTP=
WHATSAPP_WEBHOOK_VERIFY_TOKEN= ACS_WHATSAPP_CHANNEL_ID=(P)
# STORAGE   none: local disk
STORAGE_PROVIDER=local|s3|azure  MEDIA_PUBLIC_BASE_URL=  S3_ENDPOINT= S3_REGION= S3_BUCKET= S3_ACCESS_KEY= S3_SECRET_KEY=(T)
AZURE_STORAGE_CONNECTION_STRING= AZURE_STORAGE_CONTAINER=(P)
# MONITORING none: JSON logs + /health/ready
SENTRY_DSN=(T, or F self-hosted) METRICS_TOKEN=(F) APPLICATIONINSIGHTS_CONNECTION_STRING=(P) ALERT_WEBHOOK_URL=(F)
# MOBILE (public): EXPO_PUBLIC_API_URL  EXPO_PUBLIC_SENTRY_DSN  EAS_PROJECT_ID=(T)
```

## 6. Migrations

Remove the live-metadata problem instead of coping with it. **Before any model changes**, replace `create_all` in 0001 with the exact DDL it produces today. **[M]** I built a database with today's migrations, dumped it, loaded the dump into an empty one, and dumped again: identical. From then on a fresh database and an old one take the same path, so 0003+ need no "does it exist?" guesses.

Then: `0003` renames and reshapes; native enums become `text + CHECK`. `0004` adds claims, custody and support tables, and turns each old transaction into a claim plus a `legacy` custody event. `0005` adds indexes and reference data. Duplicate old phones: the oldest verified account keeps the number, others must re-verify. Non-food categories are deactivated, not deleted.

CI migrates both an empty database and a dump of the old one, then diffs the schemas. `env.py` takes an advisory lock, because every container migrates on boot.

## 7. API contract

```text
Base /api/v1 · snake_case JSON · times ISO-8601 UTC · prices as strings · Bearer auth · Accept-Language: ar|en
Error (always): {"error":{"code","message","details"}}   Page: {"items":[],"next_cursor":str|null,"has_more":bool}
Codes: ALREADY_TAKEN CLAIM_LIMIT FREE_BLOCKED OWN_LISTING HOLD_EXPIRED WRONG_CODE SESSION_EXPIRED TAP_DISABLED
       PROOF_LOCKED NOT_SUPPORTED_HERE RATE_LIMITED VALIDATION_ERROR UNAUTHORIZED FORBIDDEN NOT_FOUND

GET  /config              -> {min_app_version, features:{push,whatsapp,email,ai,routing,geocoding}, map:{provider,style_url},
                              qr_public_keys:[{kid,key}], supported_countries, currency:{code,label_ar,label_en,legacy_factor}}
GET  /governorates        -> [{code,name_ar,name_en,center:{lat,lng},bbox:[w,s,e,n],active_count}]
GET  /geo/coverage?lat&lng-> {supported, country_code, country_name_ar, country_name_en, governorate|null}
GET  /geo/search?q&lat&lng-> [{label_ar,label_en,lat,lng,governorate}]
GET  /categories          -> [{id,slug,name_ar,name_en}]

POST /auth/signup   {phone,email?,password,display_name,locale,verification_method:"whatsapp"|"email"}
                                                                   -> 202 {user_id,channel,expires_in,resend_after}
POST /auth/resend   {user_id}                                      -> 202 same
POST /auth/verify   {user_id,code}         | POST /auth/login {identifier,password}
POST /auth/refresh  {refresh_token}        -> all three {access_token,expires_in,refresh_token,user:Me}
POST /auth/logout   {refresh_token}        -> 204
POST /auth/password/forgot {identifier} -> 202 | POST /auth/password/reset {identifier,code,new_password} -> 204
GET|PATCH /users/me -> Me {id,display_name,phone,phone_verified,email,locale,governorate,role,
                           providers:[{id,name,kind,member_role}], live_claims, free_blocked_until}
DELETE /users/me -> 204 | PUT /users/me/location {lat,lng} -> 204 | DELETE /users/me/location -> 204
PUT  /users/me/devices {platform:"ios"|"android",token,provider} -> 204
GET  /users/me/notifications?cursor -> Page<{id,type,title,body,data,read_at,created_at}> | POST .../read {up_to_id} -> 204

POST /providers {name,kind,lat,lng,address_note?,photo_media_id?,phone_public?} -> Provider
GET|PATCH /providers/{id} -> Provider {id,name,kind,governorate,address_note,photo,rating_avg,rating_count,
                                       handovers_count,location:{lat,lng,exact:bool},phone|null}
GET  /providers/{id}/listings?status&cursor -> Page<Card>          # any status for members, active only for others
GET  /providers/{id}/claims?state=reserved&cursor -> Page<ClaimForGiver>    # today's pickups; cache it offline
POST /providers/{id}/members {phone} -> Member | DELETE /providers/{id}/members/{user_id} -> 204

POST /listings {provider_id?, offer_type, title, description?, category_id, media_ids[], price?, original_price?,
                quantity?, copies?, feeds_people?, allergens[]?, storage_note?, expiry_date?, expiry_class?,
                pickup_start, pickup_end, hold_minutes?, lat?, lng?, address_note?} -> {items:[Listing]}
                # no provider_id => household; lat/lng then required
GET  /listings?lat&lng&radius_km&governorate&q&offer_type&category_id&provider_kind&max_price
              &sort=nearest|ending_soon|newest|discount&limit&cursor -> Page<Card>
Card {id,offer_type,title,price,original_price,discount_percent,currency,quantity_available,feeds_people,category_id,
      provider:{id,name,kind},governorate,pickup_start,pickup_end,expiry_date,
      image:{thumb_url,url,thumbhash}|null,distance_m|null,within_radius,batch_id}
GET  /listings/{id} -> Listing = Card + {description,allergens,storage_note,expiry_class,images[],status,
                       location:{lat,lng,exact},hold_minutes,is_mine,my_claim:Claim|null}
PATCH /listings/{id} (same optional fields) | PUT /listings/{id}/stock {quantity_available} -> Listing
DELETE /listings/{id} -> 204   # withdrawn; 409 while someone holds a claim, unless ?cancel_claims=true&reason=
GET  /map?bbox=w,s,e,n&zoom&offer_type&category_id -> {bbox,zoom,clusters:[{lat,lng,count,free_count,bbox}],items:[MapItem]}
MapItem {id,lat,lng,offer_type,price,title,provider_kind}

POST /claims   (Idempotency-Key) {listing_id,quantity=1} -> 201 Claim
GET  /claims?role=receiver&state&cursor -> Page<Claim> | GET /claims/{id} -> Claim (either party)
Claim {id,state,quantity,hold_expires_at,server_time,listing:Card,
       pickup:{lat,lng,address_note,phone,provider_name},        # only while reserved
       qr_token,pickup_code,                                     # receiver only
       handover:{live_session:{id,responder_side,expires_in}|null,tap_allowed,locked_until,
                 method,strength,completed_at,handed_by_name,needs_my_confirmation}}
ClaimForGiver = Claim without qr_token/pickup_code + receiver:{display_name,phone,no_show_count,handovers_count}
POST /claims/{id}/cancel {reason?} -> Claim
POST /claims/{id}/live-number        -> {session_id,number:"4719",expires_in:120}      # generator's screen
GET  /claims/{id}/live-number/options-> {session_id,options:["2093",...x9],expires_in} # responder only; one tap
POST /claims/{id}/handover {method:"qr"|"live_tap"|"live_type"|"pickup_code"|"attest", token?, session_id?, number?,
      code?, occurred_at, client_event_id, device_location?:{lat,lng,accuracy_m}} -> Claim   # stores distance only
POST /handovers/sync {events:[{claim_id,method:"qr"|"pickup_code"|"attest",...}]} (max 50)
                          -> [{client_event_id,result:"completed"|"conflict"|"rejected",code}]
POST /claims/{id}/confirm {agree:bool,note?} -> Claim     # answer an attest; false opens a dispute
POST /claims/{id}/dispute {reason,media_ids[]?} -> 201 | POST /claims/{id}/review {rating:1..5,text?} -> 201

POST /media (multipart file) -> {id,urls:{w240,w640,w1280},width,height,thumbhash}
GET  /conversations?cursor -> Page<{id,participant:{id,name},listing_id,last_message,last_message_at,unread_count}>
POST /conversations {listing_id}|{claim_id} -> Conversation
GET  /conversations/{id}/messages?cursor (newest first) | POST ... {client_id,content} -> Message
POST /blocks {user_id} | DELETE /blocks/{user_id} | POST /complaints {target_type,target_id,claim_id?,reason,media_ids[]?}
GET  /providers/{id}/reviews?cursor -> Page<{id,rating,text,author_name,created_at}>
POST /routes {from:{lat,lng},to:{lat,lng}} -> {distance_m,duration_s|null,estimated:bool,open_url}
POST /ai/listing-draft {media_id?,text?} -> {title,description,category_id,expiry_date} | 501 when off

ADMIN  GET /admin/custody?claim_id|listing_id|user_id|phone&from&to
         -> {chain_valid,anchored_until,events:[{seq,event_type,giver,receiver,handed_by,item,method,strength,occurred_at,recorded_at}]}
       GET /admin/{complaints,users,providers,listings,jobs} | PATCH the same | GET /admin/stats | GET /admin/audit
       (every custody lookup is itself written to the audit log)
GET /health/live | GET /health/ready -> {db,worker_last_seen,jobs_dead,oldest_due_job_s}
```

## Defects → fixes

| Defect | Fix |
|---|---|
| Overselling on confirm | listing lock, atomic update, CHECK |
| CASCADE erases history | RESTRICT, `withdrawn`, custody without foreign keys |
| Pending never expires; giver cannot see scans | holds with worker plus lazy expiry; `/providers/{id}/claims` |
| Only shops give, never free; shop/factory only; non-food categories | providers and `kind`; `offer_type`; food-only seeds |
| Phone not unique | E.164, unique when verified |
| Codes never expire | HMAC, 10 min, 5 tries, 60 s resend gap, 5 per day per phone |
| Spoofable, in-memory rate limit | trusted hop count; shared counters |
| Default JWT secret; host `*` | startup refuses in production |
| Slow search | section 3 |
| Conversation N+1, unpaged messages | last message stored on the conversation; keyset on `(conversation_id, created_at, id)` |
| Reviews without a handover | need a completed claim, UNIQUE `(claim_id, author_id)` |
| Upload blocks the server; pixel bombs | thread pool, 24 MP limit |
| Server-timezone dates | one `today()` in Asia/Damascus, in Python and SQL |
| No `/users/me` | added |

**Also found, not in the brief:** `GET /products/{id}` gives the seller's phone to anonymous callers and serves hidden listings; `verify` issues a token to suspended accounts; login dies after 60 minutes with no refresh; listing images accept any URL; proximity push sends everything as Android; the Bicep template hard-codes a database password, outputs it, and opens the database to all of Azure; the API scales to zero, so the first user waits for a cold start.

## 8. Risks, and where Agent B will slip

1. **Messages may not arrive in Syria** (WhatsApp, FCM: unverified). So every state is visible by polling, and email is a full alternative.
2. **People will take the easy "handed over" button**, leaving weak records. It appears last, its share is measured per provider, and admins see outliers.
3. **Offline conflicts** are reduced and recorded, not eliminated.
4. **One database.** Backups untested are not backups; the restore drill is in the runbook.
5. **Lost keys.** Losing `PROOF_PEPPER` breaks open pickup codes; losing the anchor key breaks tamper checks. Both rotate with key ids.

I expect B to: (1) treat number-tapping as safe without counting guesses or fixing the decoys; (2) put households' exact pins or phones on public cards or maps; (3) cluster on the phone, or promise claiming while offline, both of which fail exactly when the network is weak or the app succeeds.

**Sources [S]:** [new Syrian pound, Al Jazeera](https://www.aljazeera.com/economy/2026/1/5/syrias-new-currency-removes-al-assad-family-images-seeks-to-boost-economy) · [90-day swap, intellinews](https://www.intellinews.com/syria-strips-two-zeros-off-currency-as-citizens-face-90-day-deadline-to-swap-old-pounds-417967/) · [MapLibre PMTiles](https://maplibre.org/maplibre-native/android/examples/data/PMTiles/)
