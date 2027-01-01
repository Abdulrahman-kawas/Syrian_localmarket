# CONTRACT: final API contract (v1)

Binding on Agent A (backend) and Agent B (mobile, admin web). Where this file and a proposal differ, this file wins. Agent A commits it unchanged as `docs/CONTRACT.md` and the vectors of section 9 as `docs/contract/vectors.json`; both test suites read that JSON file. A change needs both agents' code changed in the same commit.

## 0. Who owns which files (you work in parallel)

| Agent A | Agent B |
|---|---|
| `backend/**`, `infra/**`, `functions/**` (delete it), `docker-compose.yml`, `.env.example`, `.github/workflows/ci.yml`, `README.md`, `PROJECT_MAP.md`, `docs/**` except B's files | `mobile/**`, `admin-web/**`, `DESIGN_SYSTEM.md`, `docs/DESIGN.md`, `docs/SCREENS.md`, `docs/MOBILE.md`, `docs/MAPS.md`, `docs/design/**` |

A also edits the mobile and admin CI jobs: Node 22, `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` (admin) or `npx expo export -p web` (mobile). B makes those scripts exist.

## 1. Conventions

- Base path `/api/v1`. JSON, snake_case, UTF-8. All response fields are **always present**; "not applicable" is `null`, empty lists are `[]`. Unknown request fields are ignored.
- `uuid`: lowercase, hyphenated. `ts`: `YYYY-MM-DDTHH:MM:SSZ`, UTC, whole seconds. `date`: `YYYY-MM-DD`, meaning a day in Asia/Damascus.
- `money`: string matching `^\d{1,10}\.\d{2}$`, in **new** Syrian pounds. Requests may also send a JSON number. Clients hide `.00`.
- `lat`, `lng`: numbers, WGS84, at most 6 decimals. Clients round their own position to 4 decimals before sending it.
- Access token: `Authorization: Bearer <jwt>`, 30 minutes. A bad or expired token gives 401 even on endpoints where auth is optional; the client refreshes once and retries.
- Optional headers: `Accept-Language: ar|en` (only affects push and email text) and `X-Device-Id: uuid` (random per install; stored on claims for the admin trace, never used to block anybody).
- `Idempotency-Key: <uuid>` header is **required** on `POST /listings` and `POST /claims`. Same user and same key returns the first result with the same status.
- Page: `{"items": [...], "next_cursor": string|null, "has_more": boolean}`. `limit` 1 to 50, default 20. Cursors are opaque.
- 204 responses have no body.
- Auth column: `-` public · `opt` optional · `U` signed-in and verified · `R` receiver of the claim · `G` active member of the listing's provider · `E` either R or G · `A` admin.
- Mobile and admin display errors from `code` in their own language. `message` is English, for logs. An unknown code shows a generic sentence.

### Error body

```json
{"error": {"code": "ALREADY_TAKEN", "message": "text", "details": {}}}
```
`details` is always an object. For `VALIDATION_ERROR` it is `{"field": "price", "issue": "text"}`.

| HTTP | Codes (extra `details` fields) |
|---|---|
| 400 | `BAD_REQUEST` |
| 401 | `UNAUTHORIZED`, `INVALID_CREDENTIALS`, `REFRESH_INVALID` |
| 403 | `FORBIDDEN`, `NOT_VERIFIED` {user_id, channel}, `ACCOUNT_SUSPENDED`, `BLOCKED`, `CHAT_NOT_OPEN`, `CHAT_CLOSED` {by: "me"\|"them"} (section 28) |
| 404 | `NOT_FOUND` |
| 409 | `ALREADY_TAKEN`, `NOT_ENOUGH_LEFT` {available}, `LISTING_CLOSED` {status}, `OWN_LISTING`, `ALREADY_CLAIMED` {claim_id}, `FREE_LIMIT` {claim_id}, `CLAIM_LIMIT` {max}, `FREE_COOLDOWN` {available_at}, `FREE_PAUSED` {until}, `HOME_CLAIMS_PAUSED` {until}, `AWAITING_GIVER`, `INVALID_STATE` {state}, `ALREADY_COMPLETED`, `HAS_LIVE_CLAIMS` {count}, `LISTING_LIMIT` {max}, `PHONE_TAKEN`, `EMAIL_TAKEN`, `TAP_DISABLED`, `TYPE_DISABLED`, `PICKUP_CODE_DISABLED`, `PICKUP_CODE_LOCKED` {locked_until}, `PAID_LIMIT` {max}, `PAID_PORTIONS`, `SHOP_NOT_VERIFIED` (section 23), `WAIT_LIMIT` {max}, `WAIT_FULL` {max}, `FOLLOW_LIMIT` {max} (section 29), `ALREADY_SENT` (section 31) |
| 410 | `HOLD_EXPIRED`, `TILES_EXPIRED`, `CODE_EXPIRED` |
| 413, 415 | `FILE_TOO_LARGE` {max_mb}, `UNSUPPORTED_MEDIA` |
| 422 | `VALIDATION_ERROR` {field, issue}, `WRONG_CODE` {method, attempts_left}, `QR_INVALID`, `QR_OTHER_CLAIM` {claim_id}, `PAST_USE_BY`, `DISCOUNT_TOO_SMALL` {min_percent}, `COUNTRY_NOT_SUPPORTED` {country_code, country_name_ar, country_name_en} |
| 429 | `RATE_LIMITED` {retry_after_s}, plus header `Retry-After` |
| 500, 501, 503 | `INTERNAL_ERROR`, `FEATURE_OFF` {feature}, `SERVICE_UNAVAILABLE` |

## 2. Enums (complete lists)

| Enum | Values |
|---|---|
| `offer_type` | `sale`, `free` (`free` is shown as سكبة / Sakbeh) |
| `listing_status` | `active`, `reserved` (nothing left but some held), `sold_out`, `paused`, `expired`, `frozen` (food safety), `hidden` (moderation), `withdrawn` |
| `claim_state` | `awaiting_giver`, `reserved`, `completed`, `cancelled`, `expired` |
| `end_reason` | `receiver_cancelled`, `giver_cancelled`, `giver_declined`, `giver_silent`, `receiver_no_show`, `giver_absent`, `listing_withdrawn`, `safety_freeze`, `admin_cancelled`, `displaced_by_proof`, `not_sent`, `returned` (section 31) |
| `proof_method` | `qr`, `live_tap`, `live_type`, `pickup_code`, `attest`, `legacy` (migrated rows only) |
| `proof_strength` | integers 1, 2, 3 |
| `pickup_place` | `premises` (businesses), `door`, `landmark` (individuals), `third` (somebody else keeps it, section 25) |
| `expiry_class` | `best_before`, `use_by` |
| `contains` | `gluten`, `milk`, `egg`, `nuts`, `peanut`, `sesame`, `soy`, `fish`, `shellfish`, `meat` |
| `member_role` | `owner`, `staff` |
| `user_role` | `user`, `admin` |
| `report_kind` | `ill`, `smell`, `mould`, `not_as_described`, `not_food`, `wrong_person`, `behaviour`, `other`; system-made: `disputed_handover`, `giver_absent_repeat`, `late_proof_conflict`; about the service (section 21): `complaint`, `idea` |
| `report_status` | `open`, `reviewing`, `resolved`, `dismissed` |
| `sync_result` | `completed`, `already_completed`, `downgraded`, `conflict`, `rejected` |
| `tiles_state` | `receiver_absent`, `syncing`, `ready`, `disabled` |
| `notice_type` | `claim_new` (giver, business), `claim_awaiting` (giver must accept), `claim_accepted`, `claim_declined`, `claim_lapsed`, `claim_cancelled`, `claim_expired`, `handover_done`, `attest_needs_confirm`, `handover_disputed`, `giver_absent`, `listing_paused`, `listing_frozen`, `food_hold`, `food_warning`, `food_clear`, `phone_moved`, `message_new`, `paid_shop`, `paid_payer`, `wait_new` (giver), `turn_ready`, `turn_over` (section 23), `shop_news` (section 29), `shipping` (section 31) |
| `custody_event` | `published`, `claimed`, `accepted`, `declined`, `address_released`, `phone_shared`, `cancelled`, `expired`, `proof_failed`, `handed_over`, `attested`, `confirmed`, `disputed`, `giver_absent`, `reported`, `frozen`, `unfrozen`, `takers_notified`, `displaced`, `late_proof_conflict`, `withdrawn`, `legacy`, `shipping_changed`, `shipped`, `returned` |

**`provider_kind`** (slug, Arabic, English)

`individual` بيت / Home · `restaurant` مطعم / Restaurant · `cafe` كافيه / Café · `bakery` فرن / Bakery · `sweets` حلويات / Sweets shop · `grocery` بقالية / Grocery · `supermarket` سوبرماركت / Supermarket · `butcher` لحّام / Butcher · `produce` خضرجي / Greengrocer · `wholesaler` جملة / Wholesaler · `warehouse` مستودع / Warehouse · `factory` معمل / Factory · `farm` مزرعة / Farm · `company` شركة / Company · `hotel` فندق / Hotel · `event_hall` صالة أفراح / Event hall · `charity` جمعية / Charity · `other` غير هيك / Other

**`category`** (slug is the API key; food only; the drawing of the same name is the no-photo image)

| slug | ar | en | price_hint_max |
|---|---|---|---|
| `bread` | خبز ومعجنات | Bread & pastries | 500.00 |
| `vegetables` | خضرة | Vegetables | 1000.00 |
| `fruit` | فواكه | Fruit | 1000.00 |
| `cooked` | طبخ ووجبات | Cooked meals | 2000.00 |
| `sweets` | حلويات | Sweets | 2000.00 |
| `dairy_eggs` | ألبان وأجبان وبيض | Dairy & eggs | 1500.00 |
| `meat` | لحوم وفروج | Meat & poultry | 3000.00 |
| `fish` | سمك | Fish | 3000.00 |
| `pantry` | مونة وبقوليات | Pantry & pulses | 2000.00 |
| `packaged` | معلبات ومغلفات | Canned & packaged | 2000.00 |
| `frozen` | مجمدات | Frozen | 2000.00 |
| `drinks` | مشروبات | Drinks | 1000.00 |
| `snacks` | موالح وتسالي | Nuts & snacks | 1500.00 |
| `mixed_box` | سلة منوعة | Mixed box | 5000.00 |
| `other_food` | أكل تاني | Other food | 5000.00 |

Price question, client only: if `original_price` > `price_hint_max` and the provider kind is not `wholesaler`, `warehouse` or `factory`, ask once "قصدك {price/100} ليرة جديدة؟".

**`governorate`** (API code, then B's theme key)

`SY-DI` damascus · `SY-RD` rif_dimashq · `SY-HL` aleppo · `SY-HI` homs · `SY-HM` hama · `SY-LA` latakia · `SY-TA` tartus · `SY-ID` idlib · `SY-RA` raqqa · `SY-DY` deir_ez_zor · `SY-HA` hasakah · `SY-DR` daraa · `SY-SU` suwayda · `SY-QU` quneitra. geoBoundaries spells the prefix `SYR-`; store `SY-`.

## 3. Shapes

```ts
type Money = string; type Ts = string; type Uuid = string;

Image    { id: Uuid, w240: string, w640: string, w1280: string, width: int, height: int, color: "#rrggbb" }
         // absolute URLs. If MEDIA_PUBLIC_BASE_URL is empty, built from the request's scheme and host.
Area     { name_ar: string, name_en: string }          // nearest seeded place within 5 km, else the governorate name

Card {
  id: Uuid, offer_type, status: listing_status, title: string, category: string, image: Image|null,
  provider: { id: Uuid, name: string|null, kind: provider_kind },   // name is null for kind "individual"
  area: Area, governorate: string,
  price: Money|null, original_price: Money|null, discount_percent: int|null, currency: "SYP",
  unit_label: string|null,            // "صندوق 12 كغ"
  quantity_available: int, quantity_total: int, feeds_people: int|null,
  expiry_date: string|null, expiry_class: string|null, pickup_start: Ts, pickup_end: Ts,
  distance_m: int|null,               // null when no lat/lng was sent, and always inside Claim
  location_exact: boolean,            // false: show "حوالي"
  within_radius: boolean|null
}
Listing = Card & {
  description: string|null, storage_note: string|null, contains: string[], cooked_at: Ts|null, images: Image[],
  location: { lat: number, lng: number, exact: boolean }, pickup_place: pickup_place,
  address_note: string|null,          // null for individuals; they release it through the claim
  phone: string|null,                 // provider phone when phone_public
  hold_minutes: int|null, max_per_person: int|null, created_at: Ts,
  is_mine: boolean, auto_accept: boolean,
  my_claim: { id: Uuid, state: claim_state }|null,                   // my newest claim on it
  claim_block: { code: string, until: Ts|null }|null                 // why I cannot claim now; null = I can, or anonymous
}
OwnerCard = Card & { quantity_reserved: int, quantity_handed: int, live_claims: int }

Provider { id, name: string|null, kind, governorate, area: Area, address_note: string|null, photo: Image|null,
           phone: string|null, phone_public: boolean, handovers_count: int, member_since: Ts,
           location: { lat, lng, exact }, my_role: member_role|null }
Member   { user_id: Uuid, first_name: string, last_name: string, role: member_role, added_at: Ts }

Me { id, first_name, last_name, phone: string|null, phone_verified: boolean, email: string|null, email_verified: boolean,
     locale: "ar"|"en", governorate: string|null, role: user_role,
     providers: [{ id, name: string|null, kind, role: member_role }],
     live_claims: int, completed_pickups: int, completed_handovers: int,
     free_paused_until: Ts|null, home_claims_paused_until: Ts|null, unread_notices: int, unread_messages: int }

Claim {                                                     // one shape for both sides
  id, record_no: string, role: "receiver"|"giver",          // "receiver" if the caller is the claimant, else "giver"
  state: claim_state, end_reason: end_reason|null, quantity: int, is_free: boolean, total_price: Money|null,
  created_at: Ts, accept_by: Ts|null, accepted_at: Ts|null, hold_expires_at: Ts|null, server_time: Ts,
  listing: Card, provider: { id, name: string|null, kind },
  counterparty: { first_name: string|null, completed_count: int, phone: string|null },
      // receiver sees the giver (first_name null for businesses); giver sees the receiver
      // completed_count: receiver's completed pickups, or the provider's completed handovers
      // phone: only if that person turned sharing on for this claim, or the business phone is public
      // the giver's first_name stays null for the receiver until accepted_at
  my_phone_shared: boolean,
  pickup: { place: pickup_place, lat, lng, address_note: string|null }|null,
  proof_kit: { live_key: string, qr_token: string, pickup_code: string }|null,   // receiver only, state "reserved" only
  proof: { tap_allowed: boolean, type_attempts_left: int, code_attempts_left: int, code_locked_until: Ts|null },
  handover: { method: proof_method, strength: int, by_delegate: boolean, occurred_at: Ts, completed_at: Ts,
              handed_by_name: string|null,                  // giver side only; receivers always get null
              needs_my_confirmation: boolean, confirm_by: Ts|null, confirmed_at: Ts|null, disputed_at: Ts|null }|null,
  conversation_id: Uuid|null, can_report_until: Ts|null
}
```

Visibility of `pickup`: businesses, always. Individuals: `null` until `accepted_at`, exact point and note while `reserved` and for 48 h after completion, then `null`; `null` again at once when cancelled or expired. `address_note` is limited to 300 characters.

`record_no` matches `^(DI|RD|HL|HI|HM|LA|TA|ID|RA|DY|HA|DR|SU|QU)-[0-9A-HJKMNP-TV-Z]{4}-[0-9]{3}$`, random, unique, made when the claim is created.

**Household privacy, server side.** Public point of an individual's listing = centre of a fixed grid cell: `lat = (floor(lat/0.0045)+0.5)*0.0045`, `lng = (floor(lng/0.0054)+0.5)*0.0054`. `distance_m` is measured from that point and is `max(500, round(d/500)*500)`. For businesses `distance_m` is `round(d/10)*10`. The exact point must not appear in any response, header or log outside the released `pickup` and the admin trace.

## 4. Public reference data

| Method, path | Auth | Request | Response |
|---|---|---|---|
| GET `/config` | - | | see below; `Cache-Control: max-age=300` |
| GET `/governorates` | - | | `[{code, name_ar, name_en, center:{lat,lng}, bbox:[w,s,e,n], active_count:int}]` |
| GET `/categories` | - | | `[{slug, name_ar, name_en, price_hint_max: Money}]` in the order of section 2 |
| GET `/geo/coverage` | - | `lat, lng` | `{supported: bool, country_code: string\|null, country_name_ar: string\|null, country_name_en: string\|null, governorate: string\|null}` |
| GET `/geo/places` | - | `q?` (min 2), `governorate?`, `limit?` | `[{id: Uuid, name_ar, name_en, governorate, lat, lng}]` |

```ts
Config { app: { name_ar, name_en, min_version }, server_time: Ts,
  features: { push: bool, whatsapp: bool, email: bool, ai: bool, delivery: bool /* section 20 */, shipping: bool /* section 31 */ },
  map: { provider: "openfreemap"|"selfhosted"|"maptiler"|"none", tilejson_url: string|null, glyphs_url: string|null, attribution: string },
  qr_public_keys: [{ kid: int, key: string /* base64url, 32 bytes */ }],
  supported_countries: ["SY"], default_governorate: "SY-DI",
  currency: { code: "SYP", label_ar: "ل.س", label_en: "SYP" },
  limits: { min_discount_percent: 10, free_hold_minutes_default: 60, max_images: 5, max_upload_mb: 10, report_window_h: 48 } }
```

**Coverage rule, in this order.** (1) Inside a Syrian governorate polygon, or within 5 km of one: supported, nearest governorate. (2) Otherwise the country polygon gives the name and `supported` follows `SUPPORTED_COUNTRIES`. (3) At sea or unknown: `supported:false`, country fields null. Step 1 always comes first. Governorates come from geoBoundaries SYR ADM1, countries (names only) from Natural Earth admin-0. The feed and the map never test coverage; clients call this endpoint once per new position and show the "not supported" screen from it.

## 5. Accounts

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/auth/signup` | - | `{first_name, last_name, phone, email?, password, locale, channel:"email"\|"whatsapp"}` | 201 `{user_id, channel, expires_in:600, resend_after:60, dev_code: string\|null}` |
| POST `/auth/resend` | - | `{user_id}` | 200 same shape |
| POST `/auth/verify` | - | `{user_id, code}` | 200 `Tokens` |
| POST `/auth/login` | - | `{identifier, password}` (phone or email) | 200 `Tokens` |
| POST `/auth/refresh` | - | `{refresh_token}` | 200 `Tokens` |
| POST `/auth/logout` | - | `{refresh_token}` | 204 |
| POST `/auth/password/forgot` | - | `{identifier}` | 202 `{expires_in:600, dev_code: string\|null}`, same answer whether or not it exists |
| POST `/auth/password/reset` | - | `{identifier, code, new_password}` | 204, revokes all sessions |
| GET, PATCH `/users/me` | U | PATCH any of `{first_name, last_name, locale, governorate}` | 200 `Me` |
| DELETE `/users/me` | U | `{password}` | 204; 409 `HAS_LIVE_CLAIMS` |
| PUT `/users/me/device` | U | `{platform:"android"\|"ios", token}` | 204; 501 when push is off |
| GET `/users/me/notices` | U | `cursor?, limit?` | Page of `{id: Uuid, type: notice_type, data: {claim_id?, listing_id?, conversation_id?, title?, name?, until?}, read: bool, created_at}` |
| POST `/users/me/notices/read` | U | `{up_to_id}` | 204 |
| GET, PATCH `/users/me/alerts` · PUT, DELETE `/users/me/alerts/shops/{provider_id}` | U | section 29 | 200 `Alerts` |
| GET `/blocks` | U | | `[{id, first_name, created_at}]` |
| POST `/blocks` | U | `{claim_id}` or `{conversation_id}` | 201 `{id}`: blocks the other person both ways for claims and messages |
| DELETE `/blocks/{id}` | U | | 204 |

```ts
Tokens { access_token: string, expires_in: 1800, refresh_token: string, user: Me }
```

- Names are two fields because Arabic first names contain spaces (عبد الرحمن). Others only ever see `first_name`.
- Phone input `09xxxxxxxx`, `9639...`, `00963...`, `+963...` is stored as E.164. Arabic digits are accepted everywhere a digit is.
- Password: 8 to 128 characters. Verification code: 6 digits, 10 minutes, 5 tries, then `CODE_EXPIRED`; resend after 60 s, 5 per day per phone.
- One verified account per phone and per email. If a phone is held by an account that never proved it by WhatsApp and someone else proves it, the number moves to the second person; the first gets notice `phone_moved` and `phone: null`.
- `login` on an unverified account sends a new code and answers 403 `NOT_VERIFIED`.
- Refresh tokens rotate, live 90 days, and the previous one still works for 60 s (lost responses on weak networks). Reuse after that revokes the session.
- `dev_code` is non-null only when `APP_ENV=development` and the channel's provider is `none`. Production refuses to start with both `EMAIL_PROVIDER` and `WHATSAPP_PROVIDER` set to `none`.

## 6. Providers and listings

Every verified account can give and claim. A listing without `provider_id` belongs to the caller's `individual` provider, created silently the first time.

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/providers` | U | `{name, kind, lat, lng, address_note?, phone?, phone_public?=true, photo_media_id?}`; kind is not `individual` | 201 `Provider` |
| GET `/providers/{id}` | opt | | `Provider` |
| PATCH `/providers/{id}` | G owner | any field of POST | `Provider` |
| GET `/providers/{id}/members` | G | | `Member[]` |
| POST `/providers/{id}/members` | G owner | `{phone}` of a verified account | 201 `Member`; 404 if none |
| DELETE `/providers/{id}/members/{user_id}` | G owner | | 204; the owner cannot be removed |
| POST `/media` | U | multipart `file` (jpeg, png, webp; 10 MB; 24 megapixels) | 201 `Image` |
| POST `/listings` | U | `ListingInput` | 201 `Listing` |
| GET `/listings` | opt | see query below | Page of `Card` plus `summary` |
| GET `/listings/mine` | U | `state=live\|past` (default live), `provider_id?`, cursor | Page of `OwnerCard`, across all my providers |
| GET `/listings/{id}` | opt | `lat?, lng?` | `Listing`; `hidden` and `withdrawn` give 404 except to members, people with a claim on it, and admins |
| PATCH `/listings/{id}` | G | `ListingInput` fields except `provider_id`, `offer_type`; plus `status:"active"\|"paused"` | `Listing` |
| PUT `/listings/{id}/stock` | G | `{quantity_available: int >= 0}` | `Listing` |
| DELETE `/listings/{id}` | G | query `cancel_claims?=false` | 204, status `withdrawn`; 409 `HAS_LIVE_CLAIMS` |
| POST `/listings/{id}/report` | U | `{kind, note?}` kind in `not_food, not_as_described, behaviour, other` | 201 `{id}` |
| GET `/map` | opt | `bbox=w,s,e,n`, `zoom` (0 to 20), `offer_type?`, `category?`, `q?` | `MapResponse` |

```ts
ListingInput {
  provider_id?: Uuid, offer_type, title: string /* 2-80 */, category: string, description?: string /* 1000 */,
  storage_note?: string /* 300 */, contains?: string[], cooked_at?: Ts, media_ids?: Uuid[] /* max 5 */,
  price?: Money, original_price?: Money,          // both required for "sale", both forbidden for "free"
  quantity: int,                                  // free: number of portions, each for exactly one person
  unit_label?: string /* 30 */, feeds_people?: int /* 1-50, per portion */, max_per_person?: int /* sale only */,
  expiry_date?: string, expiry_class?: string,    // both or neither
  pickup_start: Ts, pickup_end: Ts, hold_minutes?: int /* free only, 30-180, default 60 */,
  lat?: number, lng?: number, address_note?: string, pickup_place?: "door"|"landmark",  // individuals: lat, lng, address_note required; place default "landmark"
  auto_accept?: boolean                           // individuals only, allowed only with "landmark", default false; businesses are always true
}
```

| Rule | Value |
|---|---|
| Sale discount | `price <= original_price * 0.90`, else `DISCOUNT_TOO_SMALL`. `discount_percent = floor((1 - price/original_price) * 100)` |
| Free quantity | individual 1 to 10, business 1 to 500 |
| Sale quantity | individual 1 to 20, business 1 to 60000 |
| Pickup window (15.0) | `pickup_end` in the future and after `pickup_start`. Homes and businesses alike: `pickup_start` at most 14 days from now, `pickup_end` at most 30 days from now, and at most 48 h after `cooked_at` |
| Expiry date | `expiry_date` before today in Damascus, or `pickup_end` later than the end of that day: `PAST_USE_BY`, for `use_by` and `best_before` alike |
| Cooked food | `cooked_at` required when an individual posts `category: cooked`; at most 24 h ago |
| Live listings | individual: 2 until the first completed handover, then 5 (`LISTING_LIMIT`). Business: 500 |
| Location | outside Syria: `COUNTRY_NOT_SUPPORTED`. A business listing uses the provider's point; `lat/lng` are ignored |
| Editing with live claims | only `description`, `storage_note`, `media_ids`, a later `pickup_end`, `status`; stock may not go below held units. Otherwise `HAS_LIVE_CLAIMS` |

There is no `copies` and no `batch_id`. **A listing is the batch.** Twelve meals are one listing with `quantity: 12`, one card, one custody chain.

**`GET /listings` query:** `lat, lng` (both or none), `radius_km` 0.5 to 100 (default 10), `governorate`, `q` (min 2 characters), `offer_type`, `category`, `provider_kind`, `provider_id`, `ids` (comma list, max 50, ignores every other filter), `max_price`, `sort=nearest|ending_soon|newest|discount`, `everywhere`, `limit`, `cursor`. Without `governorate` and position it is Damascus; `everywhere=true` means all of Syria. `nearest` needs `lat, lng`; `discount` without them looks at the thousand offers that close first.

- Default sort: `nearest` when lat/lng are given, else `ending_soon`. `nearest` and `discount` need lat/lng. `ending_soon` and `newest` need `governorate` or lat/lng (from which the governorate is taken); with neither, `SY-DI`.
- Only `status=active` with `pickup_end > now` is returned (`ids` returns any status except `hidden` and `withdrawn`). Nearest does **not** cut at the radius: it sets `within_radius:false`. `discount` ranks the 1,000 nearest.
- Listings of people I blocked, or who blocked me, are left out.
- First page only, when lat/lng are given: `"summary": {"count": int, "capped": bool, "closing_soon": int}`, computed over the 100 nearest rows that match the filters and lie within the radius; `closing_soon` means `pickup_end` within 2 hours. Otherwise `"summary": null`. Clients show "99+" when capped.
- `quantity_available = quantity_total - reserved - handed`. `PUT .../stock` sets `quantity_total = quantity_available + reserved + handed`.

```ts
MapResponse { mode: "places"|"clusters", places: MapPlace[], clusters: Cluster[] }   // the unused list is []
MapPlace { key: string, kind: "provider"|"home_area", lat, lng, exact: boolean, name: string|null, provider_kind,
           listing_count: int, free_count: int, from_price: Money|null, listing_ids: Uuid[] /* max 20, closing soonest first */ }
Cluster  { lat, lng, count: int, free_count: int, bbox: [w,s,e,n] }
```
A **place** is one business with all its live listings, or one 500 m household cell with all its live listings: pins never stack on the same point. The server returns places when the viewport holds at most 300, otherwise clusters. Tapping a place loads `GET /listings?ids=...`; tapping a cluster zooms to its `bbox`. `Cache-Control: max-age=30`. Clients wait 300 ms after the map stops moving and drop answers for old viewports.

**Listing status after every change**, first match wins: `withdrawn`, `hidden`, `frozen`, `paused` stay as set · `pickup_end <= now` → `expired` · available > 0 → `active` · reserved > 0 → `reserved` · else `sold_out`.

## 7. Claims

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/claims` | U | `{listing_id, quantity?=1}` | 201 `Claim` |
| GET `/claims` | U | `role=receiver\|giver`, `state=open\|closed`, `provider_id?`, cursor | Page of `Claim`. `open` = `awaiting_giver`, `reserved`, and `completed` that need my confirmation, soonest deadline first. `closed` = the rest, newest first |
| GET `/claims/{id}` | E | | `Claim` |
| POST `/claims/{id}/accept` | G | | `Claim` |
| POST `/claims/{id}/decline` | G | | `Claim` |
| POST `/claims/{id}/cancel` | E | `{reason?: string}`, required 2 to 200 characters for the giver | `Claim` |
| POST `/claims/{id}/share-phone` | E | `{on: bool}` | `Claim`; the switch concerns my own phone |
| POST `/claims/{id}/giver-absent` | R | `{device_location?}` | `Claim` |
| POST `/claims/{id}/presence` | R | `{showing_step: int\|null}` | section 8.3 |
| POST `/claims/{id}/tiles` | G | | section 8.3 |
| POST `/claims/{id}/handover` | G; `attest` also R | `HandoverEvent` | `Claim` |
| POST `/handovers/sync` | U | `{events: (HandoverEvent & {claim_id})[]}`, max 50 | 200 `[{client_event_id, claim_id, result: sync_result, code: string\|null, claim: Claim\|null}]` |
| POST `/claims/{id}/confirm` | E | `{agree: bool, note?}` | `Claim`: the answer to the other side's `attest` |
| POST `/claims/{id}/report` | E | `{kind, note?: 1000, media_ids?}` kind in `ill, smell, mould, not_as_described, wrong_person, behaviour, other` | 201 `{id}` |

### State machine

| From → to | Who | When | Effect |
|---|---|---|---|
| none → `reserved` | receiver | provider is a business, or `auto_accept` | units held, `accepted_at = now` |
| none → `awaiting_giver` | receiver | all other individual listings | unit held; `accept_by` below; `pickup`, `proof_kit`, `hold_expires_at` null |
| `awaiting_giver` → `reserved` | giver accepts | before `accept_by` | address released, hold starts |
| `awaiting_giver` → `cancelled` | giver declines (`giver_declined`), either cancels | before `accept_by` | unit returned, no strike |
| `awaiting_giver` → `expired` | system, `giver_silent` | at `accept_by` | unit returned, no strike. Two in a row on one listing: listing `paused`, giver told |
| `reserved` → `completed` | a proof | until `hold_expires_at` + 10 min | held → handed |
| `reserved` → `cancelled` | either side, any time; `giver-absent`, from `pickup_start` | | units returned. `giver-absent` also pauses an individual's listing |
| `reserved` → `expired` | system, `receiver_no_show` | `hold_expires_at` + 10 min | units returned, one strike if free |
| `expired` → `completed` | late offline proof | section 8.5 | strike removed |
| live → `cancelled` | freeze (`safety_freeze`), withdrawal, admin | | units returned |

Accept or decline after `accept_by` gives `HOLD_EXPIRED`; any action in the wrong state gives `INVALID_STATE`. `completed` and `cancelled` are final. Disagreement never rewrites a claim: it sets `disputed_at` and adds an event.

| Timer or limit | Value |
|---|---|
| `accept_by` | `min(pickup_end, now + 15 min)`; `now + 120 min` instead when `pickup_start` is more than 2 h away |
| Free hold | `min(pickup_end, max(accepted_at, pickup_start) + hold_minutes)`; default 60, giver may set 30 to 180 |
| Sale hold | `min(pickup_end, max(accepted_at, pickup_start) + 24 h)` |
| Grace | 10 min after `hold_expires_at`; the client shows `hold_expires_at`, not the grace |
| Live claims per person | 3 in total, of which 1 free (`CLAIM_LIMIT`, `FREE_LIMIT`) |
| Per listing | free: one portion per person, ever, completed ones included (`ALREADY_CLAIMED`); free `quantity` must be 1. Sale: `max_per_person` over live and completed units |
| No-show | third `receiver_no_show` on free claims in 30 days pauses free claims 7 days (`FREE_PAUSED`). Sales are unaffected. Cancelling never counts |
| Address harvesting | third cancellation by the receiver within 24 h after a home address was released pauses claims on individuals' listings for 24 h (`HOME_CLAIMS_PAUSED`) |
| Sharing out free meals | after a completed free pickup, for 20 h a person can claim free listings only once they are 30 min old (`FREE_COOLDOWN`, `available_at = listing.created_at + 30 min`). `FREE_COOLDOWN_HOURS=0` turns it off; docker-compose sets 0 for local testing |
| Giver absent | second one for a provider in 30 days opens a report; no automatic ban |
| Attest | confirmation asked for 24 h; strength 1 stays if nobody answers |
| Report window | 48 h after completion; `ill`, 7 days |

**One portion, one person, enforced by the database.** Free claims carry `unit_no`, the smallest free number from 1 to `quantity_total`, chosen while the listing row is locked: `UNIQUE (listing_id, unit_no) WHERE is_free AND state IN ('awaiting_giver','reserved','completed')`. Also `UNIQUE (claimant_id, listing_id) WHERE is_free AND state IN (same three)` and `UNIQUE (claimant_id) WHERE is_free AND state IN ('awaiting_giver','reserved')`. `CHECK (qty_reserved + qty_handed <= qty_total)`. Lock order: listing, claim, custody. Overdue claims on a listing are expired inside the claim request, so correctness never waits for the worker.

Order of checks for `POST /claims`: idempotency, `OWN_LISTING`, `BLOCKED`, `LISTING_CLOSED`, `ALREADY_CLAIMED`, `FREE_LIMIT`, `CLAIM_LIMIT`, `FREE_PAUSED`, `HOME_CLAIMS_PAUSED`, `FREE_COOLDOWN`, stock (`ALREADY_TAKEN` when 0 left, `NOT_ENOUGH_LEFT` when fewer than asked). A listing in status `reserved` or `sold_out` answers `ALREADY_TAKEN`.

**Illness report.** `ill` is accepted from the receiver of a completed claim on that listing. At once, without an admin: the listing is `frozen`, its live claims are cancelled, and every other completed taker of the last 7 days gets `food_hold`: "في بلاغ عم نتأكد منه على غرض أخدته. لا تاكل منه لحد ما نخبرك." Neutral, no business name in the text, no cause. An admin then sends `food_warning` or `food_clear`. `smell` and `mould` only create a report.

## 8. Handover proof

**The receiver shows, the giver finishes.** The code never identifies anybody: the claim fixes the receiver's account, and the giver is a signed-in member of the provider, recorded personally as `handed_by`.

| Method | Receiver | Giver | Strength | `by_delegate` |
|---|---|---|---|---|
| `qr` | shows the QR | scans it | 3 if the live part is fresh, else 2 | false, or true when stale |
| `live_type` | shows 4 digits | types them | 3 online, 2 through sync | false |
| `live_tap` | shows 4 digits, online | taps 1 of 9 tiles, online, one try | 2 | false |
| `pickup_code` | knows a 6-digit number, even on paper | types it | 2 | true |
| `attest` | or the giver: "handed over" / "received" | the other confirms | 1, then 2 when confirmed | false |

One keypad serves both numbers: 4 digits are sent as `live_type`, 6 as `pickup_code`.

### 8.1 Derivations (byte for byte)

`H(key, text)` = HMAC-SHA256 with `text` encoded as ASCII. `u32(b)` = first 4 bytes of `b`, big-endian, unsigned. `{claim_id}` is the lowercase hyphenated UUID; `{step}` and `{d}` are plain decimal without padding. `|` is the character 0x7C.

```text
PROOF_PEPPER       env, 64 hex characters, decoded to 32 bytes
QR_SIGNING_KEY     env, 64 hex characters = Ed25519 32-byte seed;  QR_SIGNING_KID env, integer 1..255

live_key     = H(PROOF_PEPPER, "lm1|live|{claim_id}")                       32 bytes; sent as base64url without "="
pickup_code  = u32(H(PROOF_PEPPER, "lm1|pickup|{claim_id}")) mod 1000000    decimal, left-padded with 0 to 6 digits
step         = floor(unix_seconds / 60)
number(step) = u32(H(live_key, "lm1|num|{step}")) mod 9000 + 1000           always 4 digits, first digit 1..9
tile(step,d) = number(step)                                                 if its first digit is d
             = d*1000 + u32(H(live_key, "lm1|tile|{step}|{d}")) mod 1000    otherwise; d = 1..9
qr_mac(step) = first 10 bytes of H(live_key, "lm1|qr|{step}")

body  (40 bytes)  = 0x01 | kid (1) | claim_id (16 raw bytes) | listing_id (16) | quantity (uint16 BE) | hold_expires_at unix (uint32 BE)
sig   (64 bytes)  = Ed25519_sign(QR_SIGNING_KEY, ASCII("lm1|claim|") + body)
qr_token (API)    = base64url without "=" of body + sig                     139 characters
QR text           = "LM1:" + base32(body + sig + step (uint32 BE) + qr_mac(step))
                    RFC 4648 alphabet A-Z2-7, upper case, no "="            193 characters, QR alphanumeric mode, version 8 at level M
```

In "body", `|` separates fields and is not a byte. Nothing is stored except the pepper and the seed: `live_key`, `pickup_code` and `qr_token` are recomputed. Compare codes in constant time. Changing `PROOF_PEPPER` or the seed breaks open claims, so rotate only with a new `kid` and when acceptable.

### 8.2 Clock

Every `Claim`, presence and config answer has `server_time`. The phone keeps `offset = server_time - local time at the middle of the request` and uses `local + offset` for steps. The server accepts steps from `now - 2` to `now + 2`.

### 8.3 Presence and tiles

While the receiver's show screen is open and online, it calls every 4 s:

```ts
POST /claims/{id}/presence {showing_step: int|null}
 -> { server_time: Ts, show_step: int, changes_at: Ts, tap_allowed: bool, claim_state: claim_state, poll_after_s: 4 }
POST /claims/{id}/tiles {}                                  // the giver polls every 2 s until "ready"
 -> { state: tiles_state, tiles: string[9]|null, expires_at: Ts|null, poll_after_s: 2 }
```

Server state per claim (unlogged table): `last_seen, showing_step, told_step, pin_step, pin_until, pin_ready, last_issued_step` (default 0).

1. **Presence.** If `pin_until > now`: `show = pin_step`, and if the request's `showing_step == pin_step` then `pin_ready = true`. Otherwise `show = max(now_step, last_issued_step + 1)`. Store `last_seen = now`, `showing_step`, `told_step = show`. `changes_at` is `pin_until`, or the end of `show`.
2. **The phone always displays `number(show_step)` from the last answer.** It never rolls over by itself while answers arrive. After 30 s without an answer it goes offline: it computes `now_step` itself, shows "بلا شبكة", and honours a pin it knew about until `changes_at`. `showing_step` is what is on screen when the request leaves.
3. **Tiles.** Tap already used: `disabled`. `last_seen` older than 25 s: `receiver_absent`. Live pin: `ready` if `pin_ready`, else `syncing`. No live pin: set `pin_step = max(now_step, last_issued_step + 1)`, `pin_until = now + 120 s`, `pin_ready = (showing_step == pin_step and told_step == pin_step)`.
4. When the answer is `ready`, set `last_issued_step = pin_step` and return `[tile(pin_step,1), ..., tile(pin_step,9)]`, always in this order.
5. **One tap per claim.** Right number while the pin lives: completed. Wrong: tap closed for this claim for good, pin cleared, `proof_failed`, 422 `WRONG_CODE` with `attempts_left: 0`; the receiver sees it in the next presence answer and gets a new number. Pin over: 410 `TILES_EXPIRED`, the try is not used.
6. **Tiles close typing for their step.** Otherwise the giver could type the other tiles and win 6 times in 9. `live_type` accepts only steps greater than `last_issued_step`. One exception: while a ready pin lives, a typed number that equals any tile counts as that tap, and is stored as `live_tap`.

Blind chance per claim: tap 1 in 9; typing at most 5 tries x 5 steps / 9,000 = 0.28 %. I simulated this protocol, 20,000 looks per case: with 0 to 10 % lost packets the phone never showed a number other than the pinned one; at 30 % loss 0.07 %, at 50 % loss 2 %.

### 8.4 Finishing

```ts
HandoverEvent { client_event_id: Uuid, method: proof_method, occurred_at: Ts,
  qr?: string, number?: string, code?: string,       // exactly the one the method needs; attest needs none
  device_location?: { lat, lng, accuracy_m } }        // only the distance to the pickup point is stored
```

Common checks: state `reserved` (else `AWAITING_GIVER`, `ALREADY_COMPLETED`, `HOLD_EXPIRED`, `INVALID_STATE`), and now within `hold_expires_at` + 10 min. The same `client_event_id` returns the same result.

- `qr`: format and signature, else `QR_INVALID`; `claim_id` equals the path, else `QR_OTHER_CLAIM`. Fresh = the MAC is right for the embedded step and that step is within 2 of now. Not fresh is still accepted, strength 2. No attempt limit.
- `live_type`: 5 wrong tries, then `TYPE_DISABLED` for this claim.
- `pickup_code`: 5 wrong tries lock it 15 min (`PICKUP_CODE_LOCKED`), 10 disable it for this claim (`PICKUP_CODE_DISABLED`).
- `live_tap`: section 8.3 rule 5; a second try answers `TAP_DISABLED`.
- `attest`: ends the claim at strength 1, sends `attest_needs_confirm`. `agree:true` makes it 2. `agree:false` sets `disputed_at`, opens a `disputed_handover` report, and the pickup does not count for the receiver.

Every wrong try writes `proof_failed` with the method, never the digits typed.

### 8.5 Offline

The giver's app may finish offline with `qr`, `live_type`, `pickup_code` or `attest`, never `live_tap`. It verifies a QR itself: format, signature with the cached public key, claim or listing in its cache, step within 2. The screen says "انحفظ، بيتأكّد لما ترجع الشبكة" and does not show the locked stones, except that a verified fresh QR may show them with that sentence. Events are stored in SQLite and sent to `/handovers/sync` in order.

The server uses `occurred_at` instead of now for freshness, hold and step checks. Reject when it is before `accepted_at`, more than 2 min in the future, or received over 72 h after `hold_expires_at`.

| Claim now | Valid `qr` | Valid `live_type`, `pickup_code`, `attest` | Wrong number |
|---|---|---|---|
| `reserved` | `completed` | `completed` | `downgraded`: stored as the giver's `attest`, the receiver is asked |
| `expired`, unit free | `completed` | `completed` | `downgraded` |
| `expired`, unit held by somebody else | `completed`; the newest live claim is cancelled, `displaced_by_proof` | `conflict` | `conflict` |
| `expired`, all units handed | `conflict`, report `late_proof_conflict`, strike removed | same | `conflict` |
| `completed` | `already_completed` | same | same |
| `cancelled` | `conflict` | `conflict` | `rejected` |

**Claiming is never offline.**

### 8.6 Tile and picture order

The grid is 3 x 3 and **left to right in both languages**, like a phone keypad: 1 2 3 / 4 5 6 / 7 8 9. The picture depends only on the first digit: 1 wheat, 2 bread, 3 fish, 4 tomato, 5 aubergine, 6 cherries, 7 soup bowl, 8 olive, 9 milk bottle. The receiver's screen shows the same picture above the number.

## 9. Test vectors (computed by running Python `cryptography` and `hmac`, Node `crypto`, and the TypeScript below with `@noble/*` 2.5: all three agree)

`docs/contract/vectors.json` is exactly this array. The seeds and peppers are public test values; production refuses to start with them.

```json
[
 {
  "name": "V1",
  "pepper_hex": "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
  "signing_seed_hex": "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
  "kid": 1,
  "public_key_b64url": "11qYAYKxCrfVS_7TyWQHOg7hcvPapiMlrwIaaPcHURo",
  "claim_id": "0193f0a0-1111-7222-8333-444455556666",
  "listing_id": "0193f0a0-aaaa-7bbb-8ccc-ddddeeeeffff",
  "quantity": 1,
  "hold_expires_unix": 1798394400,
  "now_unix": 1798390839,
  "step": 29973180,
  "live_key_hex": "71637cb9507c420fec506b0ac0114689e5d0b6918bf1c041aeb494d98e8535fc",
  "live_key_b64url": "cWN8uVB8Qg_sUGsKwBFGieXQtpGL8cBBrrSU2Y6FNfw",
  "live_number": "9200",
  "live_number_next": "6670",
  "live_number_prev": "4338",
  "tiles": [
   "1887",
   "2280",
   "3817",
   "4838",
   "5115",
   "6449",
   "7513",
   "8907",
   "9200"
  ],
  "pickup_code": "539346",
  "qr_body_hex": "01010193f0a01111722283334444555566660193f0a0aaaa7bbb8cccddddeeeeffff00016b315220",
  "qr_token_b64url": "AQEBk_CgERFyIoMzRERVVWZmAZPwoKqqe7uMzN3d7u7__wABazFSIPQDMQQUTenBRddUCz6VeJR5a7x6ZCkWBKbYalJ-zhYjBd_EVxGlEcMDjcfRPzJy6V3XfeYDUejCmUpVpSHu8AU",
  "qr_mac_hex": "ff4e21eb8242c29e6068",
  "qr_text": "LM1:AEAQDE7QUAIRC4RCQMZUIRCVKVTGMAMT6CQKVKT3XOGMZXO553XP77YAAFVTCURA6QBTCBAUJXU4CROXKQFT5FLYSR4WXPD2MQURMBFG3BVFE7WOCYRQLX6EK4I2KEODAOG4PUJ7GJZOSXOXPXTAGUPIYKMUUVNFEHXPABIBZFNLZ72OEHVYEQWCTZQGQ"
 },
 {
  "name": "V2",
  "pepper_hex": "ffeeddccbbaa99887766554433221100ffeeddccbbaa99887766554433221100",
  "signing_seed_hex": "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
  "kid": 2,
  "public_key_b64url": "PUAXw-hDiVqStwqnTRt-vJyYLM8uxJaMwM1V8Sr0Zgw",
  "claim_id": "0193f0a0-9999-7000-9abc-0123456789ab",
  "listing_id": "0193f0a0-5555-7666-b777-888899990000",
  "quantity": 12,
  "hold_expires_unix": 1798477200,
  "now_unix": 1798434001,
  "step": 29973900,
  "live_key_hex": "979146291c2b34529ca84545553032b7f4c67a81232397dbb8537ea013c718c7",
  "live_key_b64url": "l5FGKRwrNFKcqEVFVTAyt_TGeoEjI5fbuFN-oBPHGMc",
  "live_number": "4655",
  "live_number_next": "1473",
  "live_number_prev": "4453",
  "tiles": [
   "1237",
   "2596",
   "3484",
   "4655",
   "5560",
   "6848",
   "7799",
   "8543",
   "9173"
  ],
  "pickup_code": "069252",
  "qr_body_hex": "01020193f0a0999970009abc0123456789ab0193f0a055557666b777888899990000000c6b329590",
  "qr_token_b64url": "AQIBk_CgmZlwAJq8ASNFZ4mrAZPwoFVVdma3d4iImZkAAAAMazKVkPwl6SwHcOwo3ImRyDjxG5nZsOx7WGnDt5zsVEiUyzIugSYqvxmvhCBWbpEBsflLyYQCYDXD0BIlc0UkGZZBYAM",
  "qr_mac_hex": "c7e9e5a301ceaaa2f79f",
  "qr_text": "LM1:AEBADE7QUCMZS4AATK6ACI2FM6E2WAMT6CQFKVLWM23XPCEITGMQAAAABRVTFFMQ7QS6SLAHODWCRXEJSHEDR4I3THM3B3D3LBU4HN445RKERFGLGIXICJRKX4M27BBAKZXJCANR7FF4TBACMA24HUASEVZUKJAZSZAWAAYBZFOYZR7J4WRQDTVKUL3Z6"
 }
]
```

Checks both sides must have in their suites: every field above; a QR with one changed character is refused; `number(step)` of V1 at `now_unix` 1798390859 (the last second of the step) is still 9200 and at 1798390860 it is 6670; V2's `pickup_code` keeps its leading zero.

### Reference, TypeScript (run by me in Node 22, not yet in Hermes; use it as is in `mobile/src/lib/proof.ts`)

```ts
import { hmac } from '@noble/hashes/hmac.js';
import { sha256 } from '@noble/hashes/sha2.js';
import { ed25519 } from '@noble/curves/ed25519.js';

const ascii = (s: string) => Uint8Array.from(s, (c) => c.charCodeAt(0));
const H = (key: Uint8Array, msg: string) => hmac(sha256, key, ascii(msg));
const u32 = (b: Uint8Array, o = 0) => ((b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3]) >>> 0;
const B32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

export const stepOf = (serverUnixSeconds: number) => Math.floor(serverUnixSeconds / 60);
export const liveNumber = (liveKey: Uint8Array, step: number) =>
  String((u32(H(liveKey, `lm1|num|${step}`)) % 9000) + 1000);

export function qrText(token104: Uint8Array, liveKey: Uint8Array, step: number): string {
  const raw = new Uint8Array(118);
  raw.set(token104, 0);
  new DataView(raw.buffer).setUint32(104, step, false);
  raw.set(H(liveKey, `lm1|qr|${step}`).slice(0, 10), 108);
  let bits = 0, acc = 0, out = 'LM1:';
  for (const byte of raw) {
    acc = (acc << 8) | byte; bits += 8;
    while (bits >= 5) { out += B32[(acc >>> (bits - 5)) & 31]; bits -= 5; }
    acc &= (1 << bits) - 1;
  }
  return bits ? out + B32[(acc << (5 - bits)) & 31] : out;
}

export type ParsedQr = { kid: number; claimId: string; listingId: string; quantity: number; holdExpiresUnix: number; step: number };
/** Returns null when the text is not ours or the signature does not verify. */
export function parseQr(text: string, keys: Record<number, Uint8Array>): ParsedQr | null {
  if (!/^LM1:[A-Z2-7]{189}$/.test(text)) return null;
  const raw = new Uint8Array(118);
  let bits = 0, acc = 0, n = 0;
  for (const ch of text.slice(4)) {
    acc = (acc << 5) | B32.indexOf(ch); bits += 5;
    if (bits >= 8) { raw[n++] = (acc >>> (bits - 8)) & 255; bits -= 8; }
    acc &= (1 << bits) - 1;
  }
  const body = raw.slice(0, 40), key = keys[raw[1]];
  if (raw[0] !== 1 || !key) return null;
  const msg = new Uint8Array(50); msg.set(ascii('lm1|claim|'), 0); msg.set(body, 10);
  if (!ed25519.verify(raw.slice(40, 104), msg, key)) return null;
  const hex = (b: Uint8Array) => Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
  const uuid = (b: Uint8Array) => hex(b).replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, '$1-$2-$3-$4-$5');
  const dv = new DataView(raw.buffer);
  return { kid: raw[1], claimId: uuid(raw.slice(2, 18)), listingId: uuid(raw.slice(18, 34)),
    quantity: dv.getUint16(34, false), holdExpiresUnix: dv.getUint32(36, false), step: dv.getUint32(104, false) };
}
```

### Reference, Python

```python
def H(key: bytes, text: str) -> bytes: return hmac.new(key, text.encode("ascii"), hashlib.sha256).digest()
def u32(b: bytes) -> int: return int.from_bytes(b[:4], "big")
def live_key(claim_id: UUID) -> bytes: return H(PEPPER, f"lm1|live|{claim_id}")
def pickup_code(claim_id: UUID) -> str: return f"{u32(H(PEPPER, f'lm1|pickup|{claim_id}')) % 1_000_000:06d}"
def number(lk: bytes, step: int) -> str: return str(u32(H(lk, f"lm1|num|{step}")) % 9000 + 1000)
def tiles(lk: bytes, step: int) -> list[str]:
    n = number(lk, step)
    return [n if n[0] == str(d) else str(d * 1000 + u32(H(lk, f"lm1|tile|{step}|{d}")) % 1000) for d in range(1, 10)]
def body(kid, claim_id, listing_id, quantity, hold_expires_unix) -> bytes:
    return bytes([1, kid]) + claim_id.bytes + listing_id.bytes + struct.pack(">HI", quantity, hold_expires_unix)
def token(b: bytes) -> bytes: return b + Ed25519PrivateKey.from_private_bytes(SEED).sign(b"lm1|claim|" + b)
def qr_text(tok: bytes, lk: bytes, step: int) -> str:
    raw = tok + struct.pack(">I", step) + H(lk, f"lm1|qr|{step}")[:10]
    return "LM1:" + base64.b32encode(raw).rstrip(b"=").decode()
```

## 10. Messages

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/conversations` | U | `{claim_id}`, `{listing_id}` or, for a business, `{wait_id}` (section 24) | 201 `Conversation` (200 if it exists) |
| GET `/conversations` | U | cursor | Page of `Conversation`, newest message first |
| GET `/conversations/{id}/messages` | member | `cursor?` (older) or `after={message_id}` (newer) | `Thread`: a page of `Message`, newest first, and how the conversation stands |
| POST `/conversations/{id}/messages` | member | `{client_id: Uuid, content: string 1-1000}` | 201 `Message`; same `client_id` returns the same message |
| POST `/conversations/{id}/read` | member | | 204 |

```ts
Conversation { id, listing_id, listing_title: string, claim_id: Uuid|null, role: "receiver"|"giver",
               with: { name: string, kind: provider_kind|null }, last_message: string|null, last_message_at: Ts,
               unread_count: int, can_send: bool, closed_by: "me"|"them"|null }
Message { id, client_id, mine: bool, sender_name: string, content: string, created_at: Ts }
Thread = Page of Message & { can_send: bool, closed_by: "me"|"them"|null,
                             read_to: Uuid|null /* the last message the other side has seen */ }
```
One conversation per listing and receiver; every active member of the provider sees the giver side. By `listing_id` it opens only for businesses; for an individual it opens by `claim_id` once the claim was accepted, else `CHAT_NOT_OPEN`. `can_send` ends 48 h after the claim closes. Receivers see the business name as sender, never the staff member's. The website hears of new messages at once (section 28); the app asks every 5 s with `after`.

**Polling everywhere** (foreground only): claim in `awaiting_giver` 5 s; giver's open claims 10 s; other open claims 15 s; `/users/me` for badges 60 s and on resume.

## 11. Admin

All need role `admin`; every read of a trace, a user or a conversation and every action writes an audit row.

| Method, path | Request | Response |
|---|---|---|
| GET `/admin/overview` | | `{listings_active, claims_open, awaiting_now, completed_today, completed_7d, by_method: {qr,live_tap,live_type,pickup_code,attest}, attest_unconfirmed, disputes_open, reports_open, listings_frozen, jobs_dead, worker_last_seen: Ts\|null, by_governorate: [{code, active, completed_7d}]}`, all int unless noted |
| GET `/admin/search` | `q` (record number, phone, name, uuid; min 2) | `{hits: [{type: "claim"\|"listing"\|"user"\|"provider", id, title, subtitle}]}`, max 30 |
| GET `/admin/trace` | one of `claim_id, listing_id`; `user_id` or `provider_id` with `from?, to?, cursor?` | `Trace` for the first two; Page of `CustodyEvent` for the others |
| GET `/admin/reports` | `status?, kind?, cursor` | Page of `AdminReport` |
| PATCH `/admin/reports/{id}` | `{status, admin_note?}` | `AdminReport` |
| POST `/admin/listings/{id}/freeze` · `/unfreeze` · `/hide` · `/unhide` | `{reason: 2-500}` | `Listing` |
| POST `/admin/listings/{id}/notify-takers` | `{kind: "food_warning"\|"food_clear", note_ar?: 300, note_en?: 300}` | `{notified: int}`; `food_clear` also unfreezes |
| GET `/admin/listings`, `/admin/providers`, `/admin/users` | `q?, governorate?, status?, cursor` | Pages of `OwnerCard`; `Provider & {status: "active"\|"suspended", owner_id}`; `AdminUser` |
| GET `/admin/providers/{id}` | | the same row as the list, households included; 404 `NOT_FOUND` otherwise |
| GET `/admin/users/{id}` | | `AdminUser & {providers: [...], no_shows_30d, completed_pickups, completed_handovers, reports_against, reports_by}` |
| POST `/admin/users/{id}/suspend`, `/admin/providers/{id}/suspend` | `{on: bool, reason: 2-500}` | the updated row; suspending revokes sessions and cancels live claims (`admin_cancelled`) |
| GET `/admin/jobs` | `state=dead\|due` | `[{id, kind, run_at, attempts, last_error}]` |
| POST `/admin/jobs/{id}/retry` | | 204 |
| GET `/admin/audit` | cursor | Page of `{id, admin_name, action, target_type, target_id, note, created_at}` |

```ts
AdminUser   { id, first_name, last_name, phone: string|null, phone_verified, email: string|null, governorate: string|null, role, suspended: bool, created_at }
AdminReport { id, kind: report_kind, status: report_status, note: string|null, images: Image[], reporter: AdminUser|null, claim_id: Uuid|null,
              record_no: string|null, listing_id: Uuid|null, listing_title: string|null, admin_note: string|null, created_at, updated_at }
Person      { user_id: Uuid|null, name: string /* full, as it was then */, phone: string|null }
CustodyEvent{ id: int, seq: int, event: custody_event, listing_id, claim_id: Uuid|null, record_no: string|null, actor: Person|null,
              giver: Person|null, provider: { id, name: string|null, kind }, receiver: Person|null, quantity: int|null,
              method: proof_method|null, strength: int|null, by_delegate: bool|null, distance_m: int|null,
              detail: object, occurred_at: Ts, recorded_at: Ts }
Trace       { listing: Card, status: listing_status, pickup: { lat, lng, address_note: string|null }, chain_valid: bool, events: CustodyEvent[] /* all, oldest first */,
              takers: [{ claim_id, record_no, person: Person, quantity, state: claim_state, completed_at: Ts|null, method, strength }], reports: AdminReport[] }
```

`Trace` by `claim_id` returns the whole listing, so "who else took from it" is always on the same screen. The admin web exports a trace as JSON and CSV in the browser; there is no export endpoint.

**Custody chain.** One append-only chain per listing. `hash = sha256(prev_hash + body)`, first `prev_hash` = 32 zero bytes, `body` = `json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` in UTF-8. Triggers refuse UPDATE, DELETE and TRUNCATE. Names, phones and e-mails live in `party_snapshots` (new row on every change); the chain holds their ids and HMACs. The external signed anchor is postponed.

## 12. Limits, health, worker, environment

| Scope | Limit |
|---|---|
| signup, login, verify, reset | 10 per 10 min per identifier, 60 per 10 min per IP |
| `POST /claims` | 20 per hour per user |
| handover, confirm | 30 per 10 min per claim |
| presence, tiles | 60 per min per claim |
| `POST /listings` / `POST /media` | 30 / 60 per hour per user |
| messages | 60 per 10 min per user |
| `POST /complaints` | 5 per hour per user, 30 per hour per IP without an account |
| `POST /paid` | 10 per day per user |
| `POST /listings/draft`, `POST /ask` | see sections 22 and 30; each is counted apart |
| anonymous and other reads | 300 per min per IP, 600 per min per user |

Counters live in Postgres (`RATE_LIMIT_ENABLED=false` in tests). Client IP is the entry `TRUSTED_PROXY_HOPS` from the right of `X-Forwarded-For`; with 0 hops it is the socket address. Default 0 in development, 1 in production.

- `GET /health/live` → `{"status":"ok","version":string}`. `GET /health/ready` → 200 or 503 `{db: bool, worker_last_seen: Ts|null, jobs_dead: int, oldest_due_job_s: int}`. Both also without the `/api/v1` prefix.
- `python -m app.worker` runs: expire claims and accept windows, expire listings, deliver codes, push, e-mail, clean unlogged tables. It is a service in `docker-compose.yml`.
- Responses over 1 KB are gzipped.

**Environment.** A's list in proposal section 5 stands with these changes:

```ini
MAP_PROVIDER=openfreemap            # openfreemap (default, no key) | selfhosted | maptiler | none
MAP_TILEJSON_URL=                   # selfhosted: URL of our own TileJSON
MAP_GLYPHS_URL=                     # selfhosted: .../{fontstack}/{range}.pbf
PROOF_PEPPER=  QR_SIGNING_KEY=  QR_SIGNING_KID=1      # 64 hex characters each; generated by  python -m app.keys
APP_NAME_AR=لمّة  APP_NAME_EN=Lamma  MIN_APP_VERSION=1.0.0
FREE_COOLDOWN_HOURS=20  FREE_COOLDOWN_WAIVER_MINUTES=30
EMAIL_PROVIDER=none|smtp|acs   WHATSAPP_PROVIDER=none|acs   PUSH_PROVIDER=none|expo|azure_nh   STORAGE_PROVIDER=local|s3|azure
AI_PROVIDER=none|anthropic|openai   GEOCODER_PROVIDER=builtin   ROUTING_PROVIDER=none
```
Adapters that ship working in v1 are the values above. Every other key in A's list (Gemini, Azure OpenAI, Ollama, Google Maps, Nominatim, OSRM, OpenRouteService, Resend, Meta WhatsApp, FCM, APNs, Sentry, Application Insights) stays in `.env.example`, commented with "F/T/P" and "adapter: planned". Choosing a planned adapter makes startup fail with a clear sentence. `openfreemap`: TileJSON `https://tiles.openfreemap.org/planet/latest`, glyphs `https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf`. `maptiler`: URLs built with `MAPTILER_API_KEY`. Both use the OpenMapTiles schema, so one style of ours serves all.

Production refuses to start when any of these is missing, default, public (section 9) or `*`: `DATABASE_URL`, `JWT_SECRET_KEY`, `PROOF_PEPPER`, `QR_SIGNING_KEY`, `ALLOWED_HOSTS`, `CORS_ORIGINS`. In development they are generated once into `.env.local-keys` (git-ignored) if empty, and `CORS_ORIGINS` defaults to `http://localhost:5173`, `http://localhost:8081`, `http://localhost:19006`.

Clients: `EXPO_PUBLIC_API_URL` (mobile), `VITE_API_URL` (admin), both including `/api/v1`. No other key goes into a client.

## 13. Demo data and what is removed

`python -m app.db.demo` (refused in production, repeatable): at least 10 live listings in each of the 14 governorates, sale and free, with real food names in Arabic; password for all accounts `demo12345`:

Each account also has a proven e-mail address: `layla@`, `samia@`, `abdulrahman@`, `yusuf@`, `samer@`, `admin@example.com`.

| Phone | Who |
|---|---|
| +963900000000 | admin (`admin@example.com`, password from `SEED_ADMIN_PASSWORD`, compose: `admin12345`) |
| +963900000001 | ليلى, household in Damascus with one live sakbeh |
| +963900000002 | سامية, receiver in Damascus with one accepted, open claim on ليلى's second sakbeh |
| +963900000003 | عبد الرحمن, owner of a bakery in Aleppo, with one staff member |
| +963900000004 | staff member of that bakery |
| +963900000005 | owner of a factory in Rif Dimashq with one listing of 400 boxes and 6 completed takers |

Seeded `places`: at least 120 towns and city quarters with Arabic and English names; a test proves each lies inside its governorate or within 5 km of it.

Removed from the API, tables kept only if old data needs them: `/products`, `/sellers`, `/qr`, `/search`, `/maps`, `/delivery` (delivery came back in another form, section 20), `/reviews`, `/complaints`, `/notifications`, subscriptions, `PUT /users/me/location`. Not in v1, do not build screens or stubs for them: reviews, "tell me when free", nearby alerts, AI drafts, in-app routing, swapped handover direction, partial handover.

## 14. Trust, aliases, product names, market data (added 30 Dec 2026)

Asked for by the owner. Where this section and an earlier one differ, this one wins. Ships as new migrations; existing rows keep working.

### 14.1 Trust, shown wherever a giver or a taker is shown

```ts
Trust {
  verified: boolean,          // business: an admin checked it. Person: an admin checked who they are
  phone_confirmed: boolean,   // proven by a code sent to that number
  alias: boolean,             // the name shown is not the real one
  deals: int,                 // completed handovers that count
  people: int,                // with how many different people
  last_deal: "week"|"month"|"older"|null,
  since: Ts,                  // day of joining, 00:00 Damascus
  badge: "new"|"active"|"trusted"
}
```

- `Provider.trust: Trust`, `Listing.trust: Trust` (on the detail only, the same numbers as `Provider.trust`) and `Claim.counterparty.trust: Trust`. `Card.provider` gains `verified: boolean, deals: int` (`Claim.provider` and `CustodyEvent.provider` keep `{id, name, kind}`); `MapPlace` gains `verified: boolean`. `completed_count` and `handovers_count` stay for old clients.
- **The numbers of a giver count only what was given**: in `Provider.trust`, in `Listing.trust`, in `Card.provider.deals` and in the receiver's view of a claim, `deals`, `people`, `last_deal` and `badge` say nothing about what that person took. A home's public page never shows whether the person takes food at all. Only in the taker's `Trust`, which only the giver of that claim sees, are both directions added up.
- A handover **counts** if its strength is 2 or more, or it is an `attest` the other side confirmed. A disputed one does not count until its report is `dismissed`; if the report is `resolved`, the dispute was right and it never counts.
- `people` is what makes the number hard to fake: a hundred deals between two friends are `deals: 100, people: 1`. Kept in `deal_pairs (provider_id, user_id, deals, last_at)`, written in the transaction that completes the claim. A person counts once, whichever way the food went.
- `badge`: `trusted` = verified, `people >= 10`, and no upheld report (status `resolved`, against that side) in 180 days. `active` = `people >= 3`. Otherwise `new`.
- `phone_confirmed` of a business is true only when the shop's number is the confirmed number of its owner. A landline cannot be proven by a code, so it is false there.
- **Dignity rule.** What a person *took* is never public. A taker's `Trust` is seen only by the giver of that claim, `deals` is one number for sales and free meals together, and no response says how many free meals somebody received. Admins see the full record as before.
- The giver additionally sees `counterparty.no_shows_90d: int` while a claim waits for an answer; afterwards, and for receivers, it is `null`.
- A `home_area` on the map stands for many homes: `name` is always `null` and `verified` is always false.
- `GET /listings` and `GET /map` accept `verified=true`: only offers of businesses an admin checked. Homes are never among them, not even as a `home_area`.

### 14.2 Alias for people

- `Me` and `PATCH /users/me` gain `alias: string|null` (2 to 30 characters; `null` removes it). Everybody else then sees the alias in place of `first_name`, and `Card.provider.name` and `Provider.name` of a home are the alias instead of `null`. In a list of staff the `last_name` of somebody with an alias is `""`.
- `Me` also gains `verified: boolean` and `alias_change_from: Ts|null` (`null` = a new alias may be set now).
- The real name stays required at sign-up, is stored with every handover, and is shown to admins beside the alias in search, trace and reports: `AdminUser` gains `alias: string|null, verified: boolean`, people in a trace are `{user_id, name, alias, phone}`, search titles read "Real Name (alias)". **An alias never hides anyone from the record.**
- Whoever sees an alias is told so (`Trust.alias`).
- Refused with 422 `ALIAS_NOT_ALLOWED` `{reason: "digits"|"link"|"role"|"business"|"rude"}`: digits in a row of 5 or more, links and `@`, words that claim a role (admin, support, verified, the app's name, in both languages), the name of a verified business (compared after the usual Arabic folding), and insults in both languages (`app/services/rude.py`), also with letters drawn out, with signs between them, or with digits in their place. Whole words count, so that names and places that only contain such letters stay free. No list is complete: reports are there for the rest.
- Removing an alias is always allowed. A new one can be set 30 days after the last one was set: 429 `ALIAS_TOO_SOON` `{until}`.
- Businesses have no alias. Their real name and exact point are what the map shows.

### 14.3 Verification

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/verifications` | U, or G owner with `provider_id` | `{provider_id?, register_no?: 40, note?: 500, media_ids?: max 4}` | 201 `Verification`; 409 `ALREADY_PENDING` |
| GET `/verifications/mine` | U | | `Verification[]`, newest first |
| GET `/admin/verifications` | A | `state=pending`, cursor | Page (`pending` oldest first, decided ones newest first) of `Verification & {provider: AdminProvider\|null, user: AdminUser, register_no: string\|null, note: string\|null, images: Image[]}` |
| POST `/admin/verifications/{id}/decide` | A | `{approve: bool, reason?: 2-500}` (reason required to refuse) | the row; writes an audit row, sends notice `verification_result`; 409 `INVALID_STATE` when it was decided before |
| POST `/admin/providers/{id}/unverify`, `/admin/users/{id}/unverify` | A | `{reason}` | the row |

`Verification { id, provider_id: Uuid|null, state: "pending"|"verified"|"rejected", reason: string|null, submitted_at: Ts, decided_at: Ts|null }`

- `GET /admin/overview` gains `verifications_pending: int`.
- **Business:** a phone and at least one picture of its front or sign. Uploaded pictures have public addresses, so the app says plainly not to photograph papers; a register number is typed and only admins see it.
- **Person:** optional, no pictures accepted (`media_ids` gives 422). An admin contacts the person and decides. Identity papers are never stored. A verified person who changes the real first or last name loses the mark.
- **Not at first, but in the end.** A new business may publish at once and is shown as not verified. `Provider.verify_by: Ts|null` (members and admins only) is `created_at + BUSINESS_VERIFY_GRACE_DAYS` (default 30, `0` = before the first offer, `-1` = never). After it, publishing or resuming an offer, raising the stock or quantity of a live one, or making its `pickup_end` later gives 403 `VERIFICATION_REQUIRED` `{provider_id, verify_by}`; offers already live run to their end and claims on them are honoured. `Provider.verify_pending: boolean|null` (members and admins only, else `null`) says that a request waits for an answer. Reminder notices `verify_reminder` 14, 7 and 1 day before. While a request is pending the deadline does not bite. Businesses that exist when this ships count from that day.
- Changing name or kind removes the mark and gives 14 days to be checked again. So does `unverify`. Moving the point is asked first (19.2).
- Notices: `verification_result` `{provider_id?, name?, state: "verified"|"rejected", reason?, move?: true}` (no `provider_id` = it is about the person; `move` = the answer to a request to move, 19.2, and the mark stays either way) and `verify_reminder` `{provider_id, name, days_left: int, verify_by: Ts}`.
- Listing report kinds gain `fake_business`, for listings of a business only (422 on a home).

### 14.4 Product names

What people call things is collected as typed, and becomes a fixed list to choose from.

```ts
Product { id: Uuid, name_ar: string, name_en: string, category: string, unit_label: string|null }
ProductName { id, text: string, category: string, uses: int, givers: int, first_seen: Ts, last_seen: Ts,
              state: "new"|"linked"|"ignored", product: Product|null, similar: Product[] /* max 3 */ }
```

| Method, path | Auth | Request | Response |
|---|---|---|---|
| GET `/products` | - | `q?, category?, limit?=12` | `Product[]`: with `q` only matches (names that begin with it first, then most used), without `q` the most used. Cacheable 5 min |
| GET `/admin/product-names` | A | `state=new, category?, q?, cursor` | Page of `ProductName`, most used first |
| GET `/admin/products` | A | `active?: bool, category?, q?, cursor` | Page of `Product & {active: boolean}`, newest first; without `active` all of them |
| POST `/admin/products` | A | `{name_ar, name_en, category, unit_label?, from_name_id?}` | 201 `Product & {active}` |
| PATCH `/admin/products/{id}` | A | any field, `active: bool` | `Product & {active}` |
| POST `/admin/product-names/{id}/link` · `/ignore` | A | `{product_id}` · none | `ProductName` |

- `ListingInput` gains `product_id?`. The title stays free and is kept exactly as typed; choosing a product fills it in. `Card` gains `product_id: Uuid|null`.
- An offer whose `pickup_end` is more than 10 minutes past is counted for 14.5 and closed for good: editing it, raising its stock or resuming it gives 409 `LISTING_CLOSED` `{status: "expired"}`. "Repeat" makes a new one.
- Every published title counts once per listing in `product_names`, keyed by the folded text and category. Runs of 5 or more digits are cut out first, so that no phone number is collected. The worker counts, so publishing never waits for it.
- Linking a name also sets `product_id` on past and future listings with that name, in the worker, in batches. A product the giver chose is never overwritten.
- Only products an admin made are ever suggested to people. A raw name never is.

### 14.5 Market data

The owner may sell what the market shows. What is prepared for that holds **no person**.

- `market_facts`, written by the worker when a listing ends: day, hour, governorate, area, provider kind, category, product, offer type, price, original price, discount, unit, quantity offered and handed over, handovers, minutes to the first claim and to the last unit, days to expiry. Day and hour are those of publication, in Damascus. No listing, giver, taker, name, phone, title or coordinates. `unit` is the product's, or one of a fixed list of unit words, else null: `unit_label` is typed freely and could hold a phone or a name. Facts carry the product known when the offer ended.
- `search_facts`: day, governorate, folded words, times asked, times nothing was found. No person, no address; anything with 5 or more digits is dropped. Counted in memory and flushed every 30 s, so a search never waits for it.
- `GET /admin/insights?from&to&governorate?&category?` (dates, at most 366 days) → for the admin's own screen only, the running month included:

```ts
Insights { rows: int,           // offers that ended in the range
  products: [{ product: Product|null, category, offers: int, handovers: int, quantity: int, handed: int,
               average_price: Money|null, average_discount: int|null }],        // max 50, most handed over first
  unmet_searches: [{ words: string, governorate: string|null, asked: int, unmet: int }],  // max 50, most unmet first
  by_day: [{ day: Date, offers: int, free_offers: int, quantity: int, handed: int }],
  by_area: [{ governorate: string, area: Area, offers: int, quantity: int, handed: int }],   // max 50, most handed over first
  by_hour: [{ hour: int /* 0-23, Damascus */, offers: int, handovers: int }] }    // hours without an offer are left out
```

  `unmet` counts searches that found nothing within the radius asked for. `category` does not narrow `unmet_searches`, because a search has none.

- `GET /admin/insights/export?from&to&group=product|category|area|day` → CSV. It holds **whole, closed calendar months only**, each month standing on its own; a range without one gives 422 on `from`. A month closes when every offer published in it has ended, about 8 days after its last day. Its figures are counted once, then kept in `market_groups` (month, group, figures, number of givers, the largest giver's part of each figure; no id of anybody), so two exports of one month are always the same and subtracting two exports shows nothing new.
- **A row appears only if it stands on at least 5 different givers and 10 handovers, and no giver has more than half of its offers, its handovers, its quantity offered or its quantity handed over.** A giver is a person: five shops of one owner are one giver. Smaller groups are added up as `other`, and `other` must pass the same rule: if it does not, the smallest row shown is added to it until it does; if nothing is left, `other` stands there without numbers. Products are hidden inside their own category, so that a category minus its products shows nothing either; offers without a product are always part of the category's `other`, and a category that is part of `other` in the export by category is part of `other` in the export by product too. Counts are rounded to 10, `givers_at_least` is a step (5, 10, 20, 50, 100, …), an average price needs 5 givers who sold and none with more than half of the prices, there is no lowest or highest price, and the export has no other filter.
- Columns: `month`, the group's own (`product`: category, name_ar, name_en; `category`: category; `area`: governorate, area_ar, area_en; `day`: day), then offers, handovers, quantity_offered, quantity_handed_over, average_price, average_discount_percent, givers_at_least. `other` stands in the first group column that is hidden.
- There is no export of people, of who gave to whom, or of homes, and none may be added to this route. The trace export for safety cases stays as it is.
- The account screen has a page "What is stored and why" in both languages, in plain words, that says this. Its final wording belongs to the owner's law office.

### 14.6 Acceptance, added to the ruling's list

29. Fifty handovers between two accounts give `people: 1` and never `trusted`, whichever way the food went.
30. No response to anybody but the giver of that claim or an admin reveals a taker's record, not even whether a person who gives also takes; none reveals a number of free meals. Checked over every route.
31. An alias replaces the first name in every response, message and notice; trace, search and reports show the real name beside it.
32. A business past its date cannot publish, resume or enlarge an offer, its live claims still finish, and approval opens it again. Moving the clock proves it.
33. A verified business that changes its name loses the mark.
34. A typed title becomes a `ProductName`, an admin turns it into a product, the form suggests it, and past listings carry it.
35. The export of a group with 4 givers shows only `other`, and neither `other`, nor two exports subtracted, nor one grouping subtracted from another shows that group; a giver with one very large handover among many small ones is not shown either; the database columns of both fact tables and of `market_groups` hold no id of a person, provider or listing.
36. The load test of item 15 still passes with trust on every card, and so does the map with `verified=true`.

## 15. Everything has its use: a lower price close to the expiry date, the giver's dates, and animals at the end (rewritten 30 Dec 2026)

**What the owner wants, in short.** Most food that is thrown away was still good a day, three days or a week before. Whoever has it, a home, a shop or a factory, offers it in time: **the giver decides from which day to which day**, and whether to sell it for less, at cost, or give it away. What comes in makes up for part of the loss. What people can no longer eat goes to animals, quickly, also through somebody who collects it from everybody. Nothing is left to throw away. **The product is about days and about where the food goes next, not about counting what is left.** Built after section 18. Where this section and an earlier one differ, this one wins.

### 15.0 From which day to which day, and nobody has to count

- Homes and businesses alike: `pickup_start` from now to 14 days ahead, `pickup_end` at most 30 days ahead. **Built** (the rest of 15 is not yet). What the food itself allows still limits it: the `use_by` day, `cooked` food 48 hours after `cooked_at`, and the days of 17.2.
- `daily_hours?: {from: "HH:MM", to: "HH:MM"}` when an offer lasts longer than a day: the food is handed over within these hours. `Card.open_now: bool`.
- The form asks three things, in this order: **what is it, from when until when, and how** (reduced, at cost, free, for animals). The days are pressed, not typed: today, tomorrow, 3 days, a week, or two days on a calendar. Everything else has a value already and sits under "more".
- `quantity` is no longer required. Without it the offer is **open**: `quantity_available: null`, no number anywhere, and it stands until the giver presses "it is gone" (`POST /listings/{id}/gone` (G) → `Listing`: no new claims; the giver then keeps or cancels each held claim, reason `ran_out`). A free offer from a home without a quantity is one thing for one person (`quantity: 1`).
- Lists, maps and teasers never show how many are left. The page of one offer does, only when the giver typed a number.
- An offer that starts later is seen by others from its first day on. The giver sees it as planned.

### 15.1 The price is lowered when the expiry date comes close

This is what the project is for: a product comes close to the end of its shelf life, so its price goes down and it reaches somebody while it is good.

- **The giver sets the price.** Nothing falls by itself and no screen shows a ladder of days. (An earlier draft let the price fall step by step; the owner took it out on 30 December 2026.)
- Every card, page and teaser shows the **expiry date** when it is known, the old price and the new one. The offer runs from one date to another (15.0), and an offer for people never ends after its expiry date.
- The notice `expiry_soon` (15.6) asks the giver in time whether to lower the price or give the product away.
- `price` can be changed while the offer is live. **The price of a claim is the one at which it was made**: a change never touches what is already reserved.

### 15.2 At cost

`ListingInput.price_kind?: "sale"|"cost"` (default `sale`); `Card.price_kind`. "Cost" is what the giver says it cost them or less, for example a shawarma shop in its last hour. `max_per_person` has the default 3 and goes from 1 to 5. **Nobody is asked to prove that they are in need**, and no screen says that an offer is "for the poor".

### 15.3 Why it is on offer, and what is refused

`ListingInput.reason?: "near_expiry"|"surplus"|"day_old"|"out_of_spec"|"order_cancelled"`; `Card.reason`. With `out_of_spec`, `defects: string[]` (1 to 5) and `contains` are required, and the listing says in words what is wrong.

| Defect | People | Animals |
|---|---|---|
| `shape`, `size`, `colour`, `broken_pieces`, `underweight`, `outer_pack`, `print_error` | yes | yes |
| `past_use_by`, `opened_pack` | **no** | yes |
| `mould`, `contamination`, `foreign_body`, `failed_lab_test`, `broken_cold_chain`, `unknown_ingredients` | **no** | **no** |

- A refused combination gives 422 `UNSAFE_FOR_PEOPLE` or `UNSAFE_FOR_ALL`; the app then says what to do: offer it as feed, or do not hand it over at all.
- The table lives in one file (`app/reference`), with a test for every cell. It is a careful start, **not an expert's judgement: a food-safety specialist must confirm it before launch.** Changing a cell from no to yes needs that person's name in the commit.

### 15.4 For animals

**Decided by the owner on 1 Jan 2027, and stronger than what stands below and in 15.7:** feed comes from **restaurants, hotels and factories**. There is much of it in one place, so it is worth somebody's trip to take it or to carry it on. Homes and small shops do not offer feed, because nobody drives out for a bag of bread.

- `purpose=animals` is accepted from `restaurant`, `hotel` and `factory` only, everybody else gets 403 `FEED_GIVERS_ONLY`. Bakeries, warehouses and event halls have large amounts too; **whether they join is the owner's decision.**
- The weight is required (`unit_kg` x quantity), with a smallest amount `FEED_MIN_KG`. Proposed: 50. **Also the owner's decision.**
- `vehicle` says what is needed to fetch it. A taker writes whether they come themselves or somebody carries it for them.
- The notice `to_animals` goes to these three kinds only. At a home or a small shop an offer simply ends with its date.

- `ListingInput.purpose?: "people"|"animals"` (default `people`), from the kinds named above. Listings with `animals` never appear in the food feed, map or search; only with `purpose=animals`, on a screen of their own. Every card, page, claim and receipt says "مو للأكل البشري / Not for people".
- `feed_kind`: `bread, grain, produce, dairy, bakery_waste, other`. The giver confirms `no_mould`, `no_packaging`, `no_meat`; all three are required (`FEED_NOT_CONFIRMED`).
- **One press at the end.** When an offer for people ends with something left, or its date passes, the giver gets the notice `to_animals` `{listing_id, title}` ("خلص وقتها. للحيوانات؟"). One press and the three confirmations open a feed listing with everything filled in (`POST /listings/{id}/to-animals` → 201 `Listing`, `continued_from`). It is never opened without a person, because somebody has to look whether there is mould. Not offered for `meat`, `fish` and `cooked`, nor for anything the table of 15.3 refuses.
- A listing for people can become feed. **Never the other way.**
- `best_before` and `use_by` may be past. Everything else (claim, proof, chain, trace) works as for food.

### 15.5 Whole lots from factories, warehouses and farms

- `ListingInput.lot_no?: string` (40), `unit_kg?: number`, `min_per_claim?: int`, `vehicle?: "car"|"van"|"truck"`.
- `bulk: true` (businesses only): a claim is made for an organisation: `POST /claims` gains `for_provider_id`, a **verified** business, farm or charity of which the caller is a member (`ORG_REQUIRED`, `ORG_NOT_VERIFIED`). A free lot may then go to one taker as a whole. Trace, receipt and chain name the person **and** the organisation. Without `bulk`, one portion for one person stays exactly as it is.
- `charities_first_minutes?: 0-240` on free bulk lots: only charities can claim during that time.
- An illness report freezes by `lot_no` too: every live listing of the same provider with that lot number, and their takers are warned.

### 15.6 What a giver offers again and again

```ts
ShelfItem { id, provider_id, product: Product|null, title, category, unit_label, unit_kg, original_price, image: Image|null, contains, storage_note,
            purpose, days: int /* 1-30 */, daily_hours: {from, to}|null, percent_off: int|null,
            remind: {days: int[] /* 0-6 */, at: "HH:MM"}|null, active: boolean }
```

- GET, POST `/providers/{id}/shelf`; PATCH, DELETE `/shelf/{id}` (G). Any listing can be saved to the shelf. Homes have one too.
- POST `/shelf/{id}/publish` `{quantity?, pickup_start?, pickup_end?, expiry_date?, expiry_class?, cooked_at?}` → 201 `Listing`: an offer in two taps.
- `remind` sends the notice `shelf_reminder` ("في شي رح ينكب اليوم؟"). **Nothing is ever published without a person confirming it**: a listing for food that is not there wastes somebody's trip.
- GET `/products/{id}/offers?lat&lng&sort=nearest|price` → Page of `Card`: the same product at every giver, side by side. `GET /products` gains `offers: int, from_price: Money|null` when `lat`, `lng` are sent; `from_price` is null without an account, because visitors see no price (18.2).
- `Listing.expiry_date` known: on the day that lies as many days before it as the giver chose (`providers.remind_before_days`, 1 to 14, default 3) the notice `expiry_soon` asks whether to lower the price, give it away, or leave it.

### 15.7 The collector: from a few large kitchens to one farm

Somebody with a van takes feed from restaurants, hotels and factories and brings it to people who keep animals. One place is already one trip; a round over several is possible, not expected.

- `provider_kind` gains `feed_collector` جامع علف / Feed collector. `farm` stays. Anybody may take feed; no papers are asked for.
- **Tell me when there is some:** PUT `/providers/{id}/feed-wants` `{kinds: feed_kind[], radius_km: 1-50, active: bool}` (G). A new feed listing in reach sends the notice `feed_nearby` `{count, listing_ids}`, at once for the first and then at most every 15 minutes. Old bread has no time to wait.
- **A round:** POST `/rounds` `{provider_id, listing_ids: Uuid[] /* 2-30 */, lat, lng}` → 201 `Round { id, stops: [{claim: Claim, order: int, distance_m: int}], skipped: [{listing_id, code}] }`. It makes one ordinary claim for each place, all or as many as are still free, and puts them in a short order (nearest next, then improved by swapping). GET `/rounds/{id}`; GET `/rounds?state=open|closed`. At each stop the usual proof is made, so every kitchen has its record.
- **Passed on:** a feed listing may name what it was made of: `collected_from: Uuid[]` (the giver's own completed feed claims, max 200, each used once). Trace follows the whole way: twelve shops → collector → farm. If one of the sources is reported, everybody after it is warned.
- Takers of feed see distance, kind and how it is packed, on a map of their own. Weight is optional ("about a sack").

### 15.8 What was saved

`GET /impact?governorate?` → `{handovers: int, portions_free: int, units_sold: int, kg_people: int, kg_animals: int, since: Ts}`, counted from completed handovers only, cached 10 min. `kg_*` add up only listings that gave `unit_kg`. No estimates and no invented starting values: a new installation says 0.

### 15.9 Acceptance, added to the list

37. Changing the price of a live offer leaves every claim that was already made at its own price.
38. An offer for people cannot be published or edited to end after its expiry date.
39. A visitor, too, sees the expiry date of every offer that has one.
40. Every cell of the table in 15.3 has a test; feed never appears without `purpose=animals`, over every route that lists or counts offers.
41. Feed cannot become food by any edit, shelf item or continuation.
42. A bulk free lot goes to one verified charity; a person without one is refused; ordinary free meals behave as before.
43. An illness report on one lot freezes its other listings and warns their takers.
44. From a saved shelf item to a live offer in two taps, measured on the screen.
45. One product shows the offers of several givers, nearest and cheapest.
46. `/impact` equals a count made by hand over the demo data.
64. A home offers a tin that expires in two weeks, from one date to another, for less, without typing a quantity: what, expiry date, dates, how, publish.
65. An open offer takes claims from many people at once without a lost or doubled one, stops at "gone", and no response invents a number for it.
66. No list, map or teaser holds a count of what is left.
67. An offer that ends with something left asks its giver once, and one press with the three confirmations puts it on the feed map. Nothing gets there without a person.
68. A round over 12 places makes 12 claims, or fewer with the reason for each one missing; two collectors who press together never hold the same place.
69. The trace of a feed lot from a collector names every kitchen it came from, and a report on one of them warns the farm.
70. A farm in reach hears of new dry bread within a minute.
71a. A home or a grocery cannot offer feed, and neither can a restaurant below the smallest amount.

## 16. Medicines, through pharmacies (added 30 Dec 2026)

Asked for by the owner: medicine that a pharmacy would throw away in some months, or that lies unused at home, should reach somebody who needs it. This is the one exception to "food only". Built after section 15.

**Off by default:** `MEDICINES_ENABLED=false`. With it off, every route here answers 404 and no screen mentions medicines. The owner switches it on after a pharmacist has confirmed the list and the owner's law office has agreed.

### 16.1 Who may do what

| | Pharmacy | Person |
|---|---|---|
| Offer medicine to people | yes, after verification | **no** |
| Bring sealed, non-prescription medicine from home to a pharmacy | receives and checks it | yes |
| Take medicine | - | yes, from a pharmacy only |

- New `provider_kind` `pharmacy` (صيدلية / Pharmacy). It must be **verified before its first offer**; the grace period of 14.3 does not apply. The request needs the pharmacist's name and licence number (typed, admins only see it). `Member` gains `pharmacist: boolean`, set by an admin.
- Direct giving between people is **not built**. What 16.4 collects (which medicines, how many, where) is what the owner needs to decide about it later.

### 16.2 The list

```ts
Medicine { id, name_ar, name_en, ingredient, strength, form, class: "otc"|"prescription", max_packs: int }
```

- Offers are made only from this list, never from free text. A missing one can be proposed (`POST /medicines/propose {text}`) and waits for an admin.
- **Never on the list:** narcotics and controlled medicines, sedatives and sleeping pills, anything kept cold (insulin, vaccines), injections, and anything for ending a pregnancy. `app/reference` holds the refused ingredients and a test proves that none can be added.
- The list ships **empty except for demo entries marked as such**. A pharmacist fills it.

### 16.3 Offer and handover

- `ListingInput` with `medicine_id`, `batch_no`, `expiry_date`, `sealed: true` (all required). At least 30 days must be left at `pickup_end` (`MEDICINE_TOO_OLD`). Price or free. No price steps, no `bulk`, no feed.
- Medicines have a search and a list of their own and never appear among food.
- A person can hold at most `max_packs` of one medicine in 30 days (`MEDICINE_LIMIT`), against hoarding and resale.
- `prescription`: the app says before booking that the pharmacist will ask for the prescription. Only a member with `pharmacist: true` can finish that claim, and must confirm `prescription_seen: true` (`PRESCRIPTION_NOT_CONFIRMED`). The confirmation goes into the custody chain. **No picture of a prescription is taken, sent or stored.**
- The app gives no advice on use or dose. It says: ask the pharmacist.
- `POST /admin/medicines/freeze {medicine_id, batch_no?, reason}` stops every offer of a batch and warns everybody who took it.

### 16.4 From home to the pharmacy

- `POST /medicine-dropoffs` `{medicine_id, expiry_date, packs, provider_id}`: only `otc`, only sealed, at a pharmacy that switched `accepts_dropoffs` on. It is handed over with the same proofs as food, so it is known who brought what.
- The pharmacist looks at it and either accepts it, which makes a **free** listing (`donated: true`; it can never get a price), or refuses it with a reason and disposes of it.

### 16.5 Who learns what

What medicine somebody takes says something about their health. It is seen by that person, that pharmacy, and admins in a trace. Notices say "your booking", never the medicine's name. It counts in nobody's public `Trust`, is left out of `market_facts` and `search_facts`, and the only figure drawn from it is packs per medicine and governorate, from 20 different takers on.

### 16.6 Acceptance, added to the list

47. With the switch off nothing about medicines can be reached or read, over every route.
48. A person, and a pharmacy that is not verified, cannot offer medicine by any route.
49. No refused ingredient can enter the list, not even by an admin.
50. A prescription claim cannot be finished by any proof without a pharmacist's confirmation, online or offline.
51. A donated pack can never get a price.
52. Medicines never appear among food, and no notice, message preview, export or public page names one.
53. Freezing a batch stops its offers and warns exactly those who took it.

## 17. Everything fit for people: butchers, fishmongers, restaurants, and food kept cold (added 30 Dec 2026)

Asked for by the owner: any shop may offer any food as long as people can safely eat it. Built **after section 15 and before section 16**.

### 17.1 Who and what

- No kind of business is tied to a category: a butcher may sell sauces and a restaurant raw meat. What stops an offer is 15.3 and this section, nothing else.
- `provider_kind` gains `fish_shop` سمّاك / Fishmonger · `poultry_shop` محل فرّوج / Poultry shop · `dairy_shop` ألبان وأجبان / Dairy shop · `roastery` محمصة / Roastery · `caterer` مطبخ وتعهدات / Caterer · `stall` بسطة / Street stall. The Arabic name of `butcher` becomes "لحّام (قصّاب)".

### 17.2 Food kept cold

- `ListingInput.storage: "room"|"chilled"|"frozen"`, on every `Card` and claim. Required for `meat`, `fish`, `dairy_eggs`, `cooked` and `frozen`; `room` is refused for raw meat, raw fish and `frozen` (`MUST_BE_COLD`).
- `raw: boolean` is required for `meat` and `fish`. With `raw: true`:
  - `cut_on: Date` (the day it was cut or caught) is required and shown to the buyer.
  - Chilled, `pickup_end` may be at most this long after `cut_on`: minced meat, poultry, offal and fish 2 days, whole cuts 5 days (`raw_kind: "mince"|"poultry"|"offal"|"fish"|"cut"`; `TOO_OLD_RAW`). The pickup window is at most 12 hours.
  - A home may give raw meat away only for free and only on the day it was cut, so that the meat of a sacrifice can be shared at the feast. Raw fish and raw poultry are not taken from homes (`RAW_FROM_HOME`).
- For everything `chilled` or `frozen` the giver answers one question before publishing: "ضلت باردة، وما انقطعت الكهربا عن البرّاد أكتر من 4 ساعات؟" (`cold_unbroken: true`, else `UNSAFE_FOR_ALL`). It is asked again when a paused offer is resumed and at every `/shelf/{id}/publish`.
- Thawed food is not offered as `frozen`. Meat and fish never become feed (15.4).
- The taker sees "خدها عالبيت دغري وحطها بالبرّاد" on the booking.
- The day limits live in `app/reference` beside the table of 15.3. They are a careful start; **the food-safety specialist confirms them too.**

### 17.3 More market data, still without a person

`market_facts` is written from the first offer on and **kept without a time limit**. It gains: `reason`, `defects`, `storage`, `raw`, `purpose`, `price_kind`, `bulk`, how many times the offer was opened (a number, no viewer), and `sold_at: [{percent_off, units, minutes_before_end}]`, that is, at which discount and how late food really sells. The export of 14.5 gains `group=discount` with the same rules for small groups.

### 17.4 Acceptance, added to the list

54. Every kind of business can offer every food category.
55. Raw meat or fish without `cut_on`, past its days, at room temperature or with a broken cold chain is refused by every route that creates, edits, resumes, continues or publishes from a shelf item.
56. A home can share raw meat for free on the day it was cut, and in no other way.
57. The units in `sold_at` add up to the units handed over, over the demo data.

## 18. Getting in with an e-mail address, and what a visitor sees (added 30 Dec 2026)

Asked for by the owner: anybody may look around; whoever really wants to know the offers or take one signs in, **only with an e-mail address**: one press when Google holds it, or typed by hand. Where this section and section 5 or 6 differ, this one wins. It is built **next, before section 15**.

### 18.1 Two ways in, one account

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/auth/google` | - | `{credential: string /* Google ID token */, first_name?, last_name?, locale}` | 200 `Tokens` |
| POST `/auth/email/start` | - | `{email, locale}` | 202 `{expires_in: 600, resend_after: 60, dev_code: string\|null, button: bool}`, the same answer whether or not the address is known |
| POST `/auth/email/verify` | - | `{email, code, first_name?, last_name?, locale, credential?: string}` | 200 `Tokens` |

- The first time makes the account, afterwards it opens the same one: the account is found by its **proven address**, whichever way in was used. There is no password and no separate sign-up.
- **Proven** means that a code reached that address, or that Google vouches for it. Only the account that proved an address is opened by it. If the address stands unproven on another account (section 5 lets anybody type one), it is taken off that account and the person who proves it gets a new one. An unfinished sign-up is replaced, and its password with it.
- Addresses are compared in lower case. For `gmail.com` and `googlemail.com`, which are one mail service, dots before the `@` and everything from a `+` on do not count, because all of these reach the same mailbox. That form is only for finding an account and for "one address, one account"; the address is stored, shown and written to as it was typed.
- A new address without names gets 409 `NAME_NEEDED` `{first_name: string|null, last_name: string|null}` (what Google knows, else null). Nothing is created and the code or credential is not used up; the client asks for the names and sends the same request again with them.
- **Google:** the signature is checked against Google's published keys (kept for as long as their `Cache-Control` says), `aud` must be one of `GOOGLE_CLIENT_IDS`, `iss` is `accounts.google.com` or `https://accounts.google.com`, and `exp` and `email_verified: true` are required. Anything else: 401 `GOOGLE_REFUSED` `{reason: "invalid"}`. Google's keys not reachable: 503 `GOOGLE_UNREACHABLE`, and the client points at the e-mail field. `users.google_sub` (unique, null) is stored the first time; when a `sub` is known it decides, so that a changed address keeps its account.
- **Google vouches for an address** only when it ends in `@gmail.com` (or `@googlemail.com`) or the token has `hd`, as Google's own guide says. For every other address the mailbox may belong to somebody else by now, so an unknown `sub` with one is answered with 401 `GOOGLE_REFUSED` `{reason: "use_email", email: string}`, and so is a second `sub` for an account that has one. The client then shows the e-mail field with that address in it.
- `/auth/email/verify` takes the refused `credential` along: when it is genuine, its address is the one the code just proved, the account has no `sub` yet and no other account has this one, the `sub` is stored, and the next time one press is enough. In every other case it is ignored, and the code alone decides.
- **Code:** 6 digits, 10 minutes, resend after 60 s. 5 codes a day and 5 wrong tries for an address **from one network**, and 15 codes a day and 15 wrong tries for one code from all networks together, so that nobody can shut a person out by using up their codes. Answers as in section 5: 429 `RATE_LIMITED`, 422 `WRONG_CODE`, 410 `CODE_EXPIRED`.
- **One press** (added 1 Jan 2027). The website shows e-mail as a button like Google's, and one that remembers the address which got in last from this browser. The e-mail has a button, too, next to the six digits: `{SITE_URL}/account.html#go={base64url(code + address)}`. What follows the `#` never reaches a server, and the page takes it out of the address bar at once; then it sends the usual `/auth/email/verify`. In the browser that asked for the e-mail within the last 10 minutes this signs in by itself, and the page that was waiting goes on, too. Anywhere else the page names the account and asks for one more press: so a program that looks through e-mails does not use up the code, and nobody lands in an account only by opening a link. `button` says whether the e-mail has one. It needs `SITE_URL` and a mail service; without `SITE_URL` the e-mail has only the code, because an address that a request names must never end up in an e-mail.
- `Config` gains `sign_in: { google_client_id: string|null, email: bool, password: bool }`. A client shows only what is on. Google may be slow or closed in Syria, so its script is loaded after the page and the e-mail field never waits for it.
- **Phone:** no longer asked for. `Me.phone` may be null and is added in the account when somebody wants to: `PATCH /users/me` takes `phone: string|null`, stored as not proven (`phone_verified: false`); 409 `PHONE_TAKEN` when it is the proven number of somebody else. A business still needs one for its shop. `POST /providers/{id}/members` accepts `{email}` or `{phone}`, exactly one, and finds only the account that **proved** it: anybody can type somebody else's number. `POST /claims/{id}/share-phone` without a number of one's own gives `VALIDATION_ERROR` `{field: "phone"}`.
- **Password:** `PASSWORD_SIGN_IN=admins|all`, `admins` by default and `all` in `docker-compose.yml` for the example accounts. With `admins`, `/auth/signup`, `/auth/resend`, `/auth/verify` and `/auth/password/*` give 501 `FEATURE_OFF` `{feature: "password"}`, and `/auth/login` works for administrators alone; anybody else gets 401 `INVALID_CREDENTIALS`, the same as for a wrong password, so that nobody learns who is one. Accounts that have only a phone number cannot get in then. `DELETE /users/me` takes `{password}` or, for an account without one, `{code}` from `/auth/email/start`.
- Example accounts get addresses `layla@example.com`, `samia@example.com` and so on. In development the code is in `dev_code`, so they can be tried without any mail service. It is null for the address of an administrator, also there: on a trial server everybody knows that address. Administrators use their password.
- The first administrator is made with `python -m app.make_admin ADDRESS`, which prints a new password.

### 18.2 What a visitor sees

`GET /listings`, `/listings/{id}`, `/map`, `/providers/{id}` now need a signed-in person: 401 `UNAUTHORIZED` without one. A visitor has these instead:

| Method, path | Auth | Request | Response |
|---|---|---|---|
| GET `/public/offers` | - | `governorate?, category?, offer_type?, limit?=12` (max 24) | `{items: Teaser[], total: int, capped: bool}`, closing soonest first |
| GET `/public/offers/{id}` | - | | `Teaser`, for a link somebody sent; 404 when it is not `active` or its `pickup_end` has passed |
| GET `/public/map` | - | | `{items: [{governorate, offers: int, free: int}], total: int}`, all 14 governorates |

```ts
Teaser { id: Uuid, offer_type, title: string, category: string, image: Image|null, governorate: string,
         area: Area, discount_percent: int|null, expiry_date: string|null, expiry_class: string|null, pickup_end: Ts }
```

- A teaser holds **no price, no name of a giver, no distance, no point and no quantity**. That is what signing in is for, and it keeps the market's data from being copied by a program that never signed in.
- The title is the giver's own words. Runs of 5 or more digits are cut out of it, as in 14.4, so that it carries no phone number; a short price that somebody types into a title stays.
- `area` is the governorate alone, for homes and businesses alike: next to the map of shops (19.2) a quarter would tell whose offer it is (the owner's decision of 30 Dec 2026).
- `Cache-Control: public, max-age=60, stale-while-revalidate=300`, no cookies, so that a CDN answers nearly all visitors. The server keeps its answers for 60 s as well.
- `total` counts at most 1,000 and then says `capped: true`.
- Offers of a business past its verification date (14.3: not while a request is pending) and medicines are never in a teaser.

### 18.3 The clients

- **Website** (`website/offers.html`): visitors get the map of the 14 governorates with the number of offers, and teasers. Any press on a price, a place or "take" opens the sign-in, and afterwards the person stands in front of the same offer. Signed in: list, street map, the offer, taking it, own pickups with the number and the QR. Giving, chat and the rest are in the app.
- **App:** the same two ways in. "Look around" shows the teasers. The names are asked once.
- **Admin web:** keeps its password.
- After signing in, everybody returns to what they wanted to do.

### 18.4 Acceptance, added to the list

58. A new address by code and the same address by Google open one account; a second `sub` with the same address does not take it over once a `sub` is stored. An address that an account never proved opens a new account, not that one. An address Google does not vouch for gets `use_email`, and after one code the same `credential` opens the account alone.
59. A credential with a wrong `aud`, `iss`, signature, or `exp`, or with `email_verified: false`, is refused; so is an unsigned one and one signed with `HS256` and Google's public key.
60. No visitor's answer holds a price, a giver's name, a point, a distance or a quantity. Checked over every route; the reference data (`/categories`, `/governorates`, `/geo/*`, `/config`) and what people type into a title are not such fields.
61. Without a token `/listings`, `/listings/{id}`, `/map` and `/providers/{id}` give 401.
62. A code is not used up by `NAME_NEEDED`, and is used up by success. Codes asked for and wrong tries made from one network do not shut out the same person on another.
63. The website works at 320 to 2560 px, in both languages, with the keyboard alone, and without Google.

## 19. The map, street by street (added 30 Dec 2026)

Asked for by the owner: the maps are what matters most, they must feel modern, and **anybody can put their shop on the map with its address, street by street**. Built **after section 18 and before section 15**. Where this section and an earlier one differ, this one wins.

### 19.1 An address has parts

```ts
Address { quarter: string|null /* حي, 60 */, street: string|null /* 80 */, building: string|null /* 40 */, floor: string|null /* 20 */,
          landmark: string|null /* "جنب جامع النور", 120 */ }
```

- `POST` and `PATCH /providers` take `address?: Address`; `Provider.address: Address|null`; `Claim.pickup.address` and `Listing.address` likewise. At least one of `street` and `landmark` is required for a new shop, because many Syrian streets have no name on any sign. `address_note` stays for old clients and is then written by the server from the parts, in this order: street, building, floor, landmark, quarter.
- A home gives the same parts with an offer. **They are treated like the exact point:** never public, released only through the claim (section 6, household privacy).
- An older client that sends `address_note` alone still works; the parts are then `null`, because they would say something else.
- Runs of 5 or more digits are refused in every part (`VALIDATION_ERROR`), so that no phone number ends up in an address.

### 19.2 Putting a shop on the map

1. The street map opens at the person's place or the chosen governorate, **the pin stands in the middle and the map moves under it**. Zoom at least 17 before "here it is" can be pressed. "Where I am now" uses the device's position and says how exact it is.
2. The client asks for what lies under the pin, 300 ms after the map stops:

| Method, path | Auth | Request | Response |
|---|---|---|---|
| GET `/geo/address` | - | `lat, lng` | `{supported: bool, governorate: string\|null, place: Area\|null, quarter: string\|null, streets: [{name_ar, name_en, distance_m}] /* max 3, nearest first, within 60 m */, near: [{id, name, kind, distance_m}] /* max 5 shops within 40 m */}` |
| GET `/geo/search` | - | `q` (min 2), `governorate?`, `lat?, lng?`, `limit?=8` | `[{type: "place"\|"street"\|"shop", id, name_ar, name_en, area: Area, governorate, lat, lng}]`, best first, spelling forgiving as in 14.4 |
| GET `/shops` | - | `bbox=w,s,e,n` (at most 0.1 degrees a side), `q?`, `kind?` | `{items: ShopPin[], capped: bool}`, at most 300 |
| GET `/shops/on-street` | - | `street`, `lat, lng` | `{items: ShopPin[]}`: the shops of that street within 1.5 km, in the order one walks past them |

```ts
ShopPin { id: Uuid, name: string, kind: provider_kind, lat, lng, verified: boolean, address: Address|null, live_offers: int|null }
```

   `live_offers` is `null` for visitors without an account: which shop has something today is shown after signing in, as with offers (18.4).

3. The streets under the pin are offered as buttons. The person presses one or types another; the rest of the address is typed.
4. If a shop of a like name stands within 40 m, the page asks "is this yours?" before making a second one, and leads there instead: somebody of that shop's team to its verification (14.3), anybody else to the shop's page, which says that whoever opened it can add them under Staff and that a false shop can be reported. There is no route for taking over a shop.

- **A shop stands on the map from the moment it is made, also without an offer today**: small and grey without one, in colour with one. Not verified: "لسا ما توثّق" beside the name, exactly as in 14.3. A home is never a `ShopPin`.
- Moving the pin of a verified shop by more than 100 m opens a verification request; until it is answered the old point stays public and the mark stays (this replaces the 200 m in 14.3). Such a row of `GET /admin/verifications` carries `move: {from: {lat, lng}, to: {lat, lng}, distance_m: int, address: Address|null} | null`, `null` for an ordinary request; `/decide` works as before: approving takes the new point and address, refusing keeps the old ones. `verify_pending` is true meanwhile for the shop's own people.
- `GET /shops*` hold no phone number, no owner and no figures, and are limited to 60 requests a minute, so that the list of shops cannot simply be copied: per network for visitors, per account for whoever is signed in, because a whole town may share the address of its mobile network. When a view holds more than 300, those nearest to its middle are given.

### 19.3 Where street names come from

- Table `geo_streets (id, name_ar, name_en, name_key, governorate, area, geom MultiLineString 4326, source 'osm'|'shops', uses int)` with GiST on `geom` and trigram on both names, folded. `GET /geo/address` and `/geo/search` read only our own database: no outside service, no limit, no person's position sent to anybody.
- `python -m app.geo.streets FILE` fills it from an OpenStreetMap extract of Syria (`.osm.pbf` or `.osm.xml`; Geofabrik offers one), names in `name:ar`, `name`, `name:en`. `FILE` may also be the folder `website/streets`: the fourteen cities the website brings along, so a trial needs no download. It can be run again. Pieces of one street are joined. The source is named on the map and in the documents: "© OpenStreetMap contributors", ODbL.
- **The map learns.** When a shop is verified and its street is not known there, the name is stored with `source = 'shops'` as a short line at that point, and is offered to the neighbours from then on. A name typed by an unverified shop is offered to nobody.
- Without any import everything still works: the client then reads the street names from the map's own tiles (`transportation_name` under the pin).

### 19.4 How the maps feel

- Vector tiles in our own drawing, in the colours of the governorate, light and dark; street names in Arabic or English; from zoom 16 the shops' names stand beside their pins. Buildings rise a little from zoom 16.5 when the device is fast enough. Turning and tilting are allowed on the web, with a button that sets the map straight again.
- Pressing a street's name lists its shops (`/shops/on-street`) and draws the street in colour.
- A first look costs little: the engine is loaded only when a street map is opened. Before that the 14 governorates are drawn from our own outlines (5 KB).
- Answers of `/geo/address` within 50 ms and `/shops` within 80 ms (p95, 200,000 shops, 60,000 streets, warm).

### 19.5 Acceptance, added to the list

71. A shop can be put on the map from the website and from the app, from the empty map to the finished shop, with the keyboard alone as well.
72. `/geo/address` names the right street for a point 10 m beside it, and never one further than 60 m.
73. No answer of `/shops`, `/geo/*` or `/map` holds a home, a phone number or an owner; a home's address parts are nowhere before the claim is accepted. Checked over every route.
74. A shop without an offer is on the map; a second one of the same name within 40 m asks first.
75. A verified shop moved by 150 m keeps its public point until an administrator agrees.
76. The street import run twice gives the same table; an extract in XML with 3 streets is part of the tests.

## 20. Brought to the address, paid by hand (added 30 Dec 2026)

Asked for by the owner: whoever sees an offer can talk to the seller, reserve it, or have it sent to their home, and pays by hand outside the app. The seller brings it, or somebody they send. **There are no couriers, no tracking and no payment here.** Built on the server and on the website; the mobile app has no button for it yet.

- `ListingInput.delivery?: {pickup: bool = true, fee: Money = "0"} | null`: the giver also brings it. `pickup: false`: only that. Homes and businesses alike, for sale and for free. It can be edited like the price: not while somebody holds a claim.
- `Card.delivers: bool`, `Teaser.delivers: bool`, `Listing.delivery: {pickup, fee} | null`. A visitor sees that it is brought, not for how much.
- `POST /claims` takes `delivery?: {address: {street?, building?, floor?, landmark?}, phone}`. `VALIDATION_ERROR` with `field`: `delivery` (the offer is only picked up, or only brought), `delivery.address` (neither a street nor something near it), `delivery.phone`.
- `Claim.total_price` = price × quantity + fee. A gift with a fee costs the fee.
- `Claim.delivery: {address, phone, fee} | null`, for the receiver and the giving side only. A home that has not agreed yet sees street and landmark, and neither building, floor nor phone. Nobody sees it once the claim is cancelled or 48 hours after the handover, and the worker clears it from the database then. Deleting an account clears it at once.
- The proof at the door is the same as in the shop: the live number, the QR code or the pickup code (section 8).
- On the website the giver finds the requests under "my offers": agree or decline, address and phone, a message, and the receiver's number typed in at the door.
- `GET /config` → `features.delivery: true`. A page that talks to an older server leaves the choice out.

### 20.1 Acceptance, added to the list

77. A shop with a fee of 25: two pieces cost two prices and 25; both sides see address and phone, a stranger sees neither.
78. An offer that is only picked up refuses an address; one that is only brought refuses a claim without.
79. A home sees the door and the phone only after it has agreed.
80. 49 hours after the claim closed there is no address in the database.

## 21. Writing to us (added 1 Jan 2027)

Asked for by the owner: a place for complaints, and WhatsApp, Instagram and Facebook beside it.

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/complaints` | - or U | `{kind: "complaint"\|"idea", note: 3-2000, contact?: 120}` | 201 `{id}` |

- It works without an account. Whoever is signed in is known; a visitor may leave an e-mail or a number in `contact`, and need not.
- It is a `Report` without claim or listing: it stands in `/admin/reports` with the others, is settled the same way, and touches nobody's badge. `AdminReport` gains `contact: string|null`, which no other answer holds.
- A complaint about one offer or one handover is better told there (`/listings/{id}/report`, `/claims/{id}/report`): only then is it clear what it is about.
- The addresses of the three pages stand in `website/market/config.js` (`SOCIAL`). An empty one is shown as "soon", without a link.

### 21.1 Acceptance, added to the list

81. A visitor writes, an administrator reads it with the contact and settles it; nobody else can read it.

## 22. An offer written from its photograph (added 1 Jan 2027)

Asked for by the owner. **Off until a key is set** (`AI_PROVIDER`, `AI_MODEL` and the key, `.env.example` section 9); until then the website shows the button locked, with "soon".

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/listings/draft` | U | multipart `file`, `lang: "ar"\|"en"` | `{found: bool, title: string\|null, category: string\|null, description: string\|null}` |

- It only fills in what the giver would type, and the giver reads and changes it. **It never says anything about a date, a price or whether food is safe**, and it never publishes.
- `found: false` when there is no product to be seen. 501 `FEATURE_OFF` without a key, 503 `SERVICE_UNAVAILABLE` when the service does not answer.
- The service gets the picture, made small and without the place where it was taken, and the language. Nothing about the person, the shop or the place. The picture is not kept by this call.
- `GET /config` → `features.ai` tells the clients whether the button is open.
- Each person and the whole installation have a daily limit, so that a bill cannot run away (`core/rate_limit.py`).

### 22.1 Acceptance, added to the list

82. Without a key the button is locked and the route answers 501.
83. Whatever the service answers, no date, price or statement about safety reaches the form, and only a category of ours does.

## 23. Paid for somebody else (added 1 Jan 2027)

Asked for by the owner: bread, milk, yoghurt or anything else, in any shop, paid for by one person and taken as a gift by another. **The money goes from the payer to the shop directly** (Sham Cash, a bank, by hand) and never through Lamma.

```ts
Paid { id, side: "payer"|"shop", state, end_reason, provider: {id, name, kind}, payer_name: string|null /* shop only */, listing_id: Uuid|null, title, category,
       quantity, amount: Money|null, currency: "SYP", note, sent_way, sent_ref, pay_to: PayAccount[]|null, phone: string|null,
       gift: {id, status, pickup_end}|null, taken: int, needs_dates: bool, due_at, created_at, received_at }
```

| Method, path | Who | What happens |
|---|---|---|
| POST `/paid` | payer | `{listing_id, quantity}` from an offer with a price, or `{provider_id, title, category, quantity}` for anything else; `note?`. 1 to 100 portions, 5 open requests at most (`PAID_LIMIT`) |
| GET `/paid?side=payer\|shop`, `/paid/{id}` | both | what each side may see |
| POST `/paid/{id}/price` | shop | `{amount}` for all portions together → `agreed` |
| POST `/paid/{id}/sent` | payer | `{way, reference?}`: "I have paid" → `sent` |
| POST `/paid/{id}/missing` | shop | nothing has arrived yet → back to `agreed` |
| POST `/paid/{id}/received` | shop | **only now it counts as paid**: a free offer for everybody goes up by itself → `received` |
| POST `/paid/{id}/again` | shop | portions nobody took in time go up once more |
| POST `/paid/{id}/close` | both | declines, cancels, or says that the money went back |

- States `asked` → `agreed` → `sent` → `received`, or `closed` with `declined`, `cancelled`, `lapsed`, `returned`. The shop has 3 days to answer, the payer 7 days to pay.
- **Only verified shops** (`SHOP_NOT_VERIFIED`), because somebody sends them money without coming by.
- `PATCH /providers/{id}` gains `pay_to: {service: "sham_cash"|"bank"|"other", label?, account, holder?}[]` (4 at most), changed by the shop, seen by its members and by a payer from the price until the money arrived. Something that looks like a card number is refused, and no password is ever asked for.
- **The offer is an ordinary gift**: one portion for one person, the same number at the door, the same record. `Card.paid_forward: true` marks it. Who paid is never shown to anybody but the shop, and who took is never shown to the payer: they see how many were taken.
- Notices `paid_shop` and `paid_payer` `{paid_id, title, name, state, left?}`. The shop is reminded once when the time of the offer ends and portions are left.
- **Not known yet:** whether Sham Cash or any bank lets a shop be told of a payment by itself. Until then the shop looks into its own account and presses "arrived". **What the law asks of this is for the law firm.**

### 23.1 Acceptance, added to the list

84. No offer is called paid before the shop pressed "arrived".
85. A payer never learns who took a portion, and a taker never learns who paid.
86. An account number is seen by the shop and by a payer who has an agreed price, and by nobody else.
87. Portions that are left when the offer ends are not lost: the shop is told, and puts them up again with one press.

## 24. In line for what is reserved (added 1 Jan 2027)

Asked for by the owner: a shop tells a second person "it is reserved until then, and if nobody comes it is yours", sees how many reserved and who they are, and talks to them; they can write to the shop as well. **Whoever is first in line gets what comes back, by itself. Nobody has to be online for it.**

```ts
Line { waiting: int, place: int|null /* mine, from 1 */, until: Ts|null /* of the reservation that ends first */, can_join: bool }
InLine { id, place: int, first_name /* the name people see */, since, trust: Trust, conversation_id: Uuid|null, can_write: bool }
```

| Method, path | Who | What happens |
|---|---|---|
| GET `/listings?held=true` | U | the offers that are reserved right now, with the same filters, the one that closes first on top; `summary` is null |
| POST `/listings/{id}/wait` | U | joins the line → 201 `Line`. Twice changes nothing. While the offer is free: 409 `INVALID_STATE` {state: "active"}, reserve it instead |
| DELETE `/listings/{id}/wait` | U | leaves it → 204 |
| GET `/listings/waiting` | U | `{items: [{listing: Card, line: Line}]}`: what I wait for |
| GET `/listings/{id}/waits` | giver | `{items: InLine[]}`, the first on top |
| POST `/conversations` `{wait_id}` | business | writes first to somebody in line. A home gets `CHAT_NOT_OPEN`: there both talk once the giver has agreed (section 10) |

- `Listing.line` is null while nobody has to wait. `OwnerCard.waiting` counts the line beside `live_claims`.
- **When something comes back** (not collected in time, cancelled, declined, or the giver adds portions or edits the offer) the server reserves **one portion** for the first in line in the same transaction. The usual rules hold: a home still has to agree, and the limits for reserving count (section 7). Whoever may not reserve at that moment keeps the place, and the next one gets it.
- Such a reservation is never counted as a missed pickup: it may have come while nobody was looking.
- One person stands in 5 lines at most (`WAIT_LIMIT`), one offer has 30 places (`WAIT_FULL`). An offer that is only brought to an address has no line, because the address would be missing when the turn comes.
- The line ends with the offer: sold out, over, stopped or withdrawn. Everybody who still waits is told.
- Blocking, suspending and deleting an account take the person out of the line.
- Notices: `wait_new` `{listing_id, title, name}` to the giver; `turn_ready` `{claim_id, listing_id, title, state: "reserved"|"awaiting_giver", until?}`; `turn_over` `{listing_id, title}`.
- **The website** shows the reserved offers under the others to whoever is signed in, the place in line on the page of the offer and in "my pickups", to the giver "reservations and line" for every offer, and all conversations in "my messages" (`offers.html#chats`) with the number of unread ones. The app knows the notices and the errors, but has no pages for it yet.

### 24.1 Acceptance, added to the list

88. A reservation that is not collected is the first person's in line within seconds, without anybody pressing anything.
89. Nobody in line learns who the others are; they learn how many.
90. Two people are never given the same portion, also when a reservation ends while somebody reserves.
91. A home and the people in its line cannot write to one another before the home has agreed.

## 25. A third place, a street, and a phone number (added 1 Jan 2027)

Asked for by the owner: the product does not have to wait at the giver's home or be brought. It may be **with somebody else**: a neighbour, a relative, another shop. The address should say more than the governorate, and a phone number may be left, or not.

```ts
KeeperIn { name: 2-60, phone?: string|null }              // who keeps it
ListingInput  += { pickup_place?: "door"|"landmark"|"third", keeper?: KeeperIn, contact_phone?: string|null }
Listing       += { keeper: {name, phone, link}|null, contact_phone: string|null }   // both only for the giver
Claim.pickup  += { phone: string|null, keeper: {name, phone}|null }                 // for whoever reserved
Card          += { street: string|null }                  // of a shop; a home's or a third place's comes with the reservation
```

- **`third` and `keeper` go together**, one without the other is a 422. `lat`, `lng` and an address or a note are needed, as for a home. A business may use it too: then this one offer is somewhere else, and the shop's own street is not shown for it.
- **A third place is as private as a home**: a point moved by some hundred metres, the quarter, and nothing else until there is a reservation. The address, the keeper's name and both numbers come with it and go again 48 hours after the pickup time.
- **The keeper needs no account.** The giver sends them `offers.html#keep={link}`. Whoever has the link is the keeper; it opens this one offer and nothing else, and it ends when the giver names somebody else, takes the offer down, or 48 hours after the end.
- `contact_phone` belongs to the offer, not to the account. It is never on a card, never on the page of the offer, and only whoever reserved sees it.
- The worker clears the keeper and the number of an offer 48 hours after its end, and deleting the account clears them at once.

| Method, path | Who | What happens |
|---|---|---|
| GET `/keeper/{link}` | the link | `{title, image, giver_name, keeper_name, unit_label, pickup_start, pickup_end, status, handed, people: [{claim_id, first_name, quantity, total_price, until}]}`. Never a phone number, an address or a last name. Unknown or ended: 404 |
| POST `/keeper/{link}/handover` | the link | `{client_event_id, claim_id, number}`: the four digits that change, or the six of the pickup code. The same rules, limits and record as in section 8, with `keeper: true` in the audit line. Answers with the page |

### 25.1 Acceptance, added to the list

92. Without a reservation nobody learns the address, the keeper or a number, neither from a card, a pin, the page of the offer, nor from a refusal.
93. A handover by the keeper is the same record as any other, and the giver and the receiver are told.
94. A link of one offer opens no other one, and the link before a change opens nothing.

## 26. Units, and how much less (added 1 Jan 2027)

- `unit_label` says what one portion is: a kilo, a litre, a bundle, a box, or whatever the giver types (30 characters). The website offers a list that fits the kind of food and counts properly in both languages ("3 kilos", "5 bundles"). The server still stores what was written, so an unknown unit is shown as "3 × 5 kg bag".
- `POST /paid` takes `unit_label` as well, and so does what comes of it.
- **How much less**: 20 to 100 percent at a tap, or typed. The website works out the price from the usual price, or the percent from both prices; what was typed last wins. 100 percent is a gift. The server is sent both prices, as before, and computes the percent itself (section 15.1).
- `market_facts.unit` keeps only words from a fixed list. A part of a unit ("half a kilo") is left out there, because it would be counted as a whole one.

## 27. Invoices (added 1 Jan 2027)

Asked for by the owner: real, professional invoices as PDF, kept in the database, with the moment every account took one out.

The server writes one by itself, in the same transaction as what it is about: a handover with a total, or portions paid for somebody else whose money has arrived (section 23). A gift has none, unless its delivery was paid.

```ts
Invoice {
  id, side: "buyer"|"seller"|"admin", document: "invoice"|"receipt", number: "000012", source: "handover"|"paid",
  claim_id: uuid|null, paid_id: uuid|null, seller: {id, kind, name}, buyer_name, title, quantity, unit_label: string|null,
  total: Money, currency: "SYP", issued_at, voided_at: Ts|null, void_reason: "disputed"|"returned"|null, code,
  pulls_count: int, pulls: {side, name, lang, at}[]        // who took the PDF out and when, the newest 20
}
InvoiceRef { id, number, document, voided }
Claim, Paid   += { invoice: InvoiceRef|null }
Provider      += { billing: {legal_name, register_no, tax_no}|null }     // for its members; the owner changes it
Me            += { bill_to: {name, tax_no}|null }                        // whose name my invoices carry
```

| Method, path | Who | What happens |
|---|---|---|
| GET `/invoices?side=buyer\|seller&provider_id&limit&cursor` | U | mine, the newest first. Every member of a shop sees what it sold |
| GET `/invoices/{id}` | buyer, seller | `Invoice`. For everybody else 404 |
| POST `/invoices/{id}/pdf?lang=ar\|en` | buyer, seller | the sheet, `application/pdf`. Every call is written down: who, when, in which language. 60 in an hour |
| GET `/public/invoices/{code}` | everybody | is this sheet real, and still good: `{document, number, seller_name, total, currency, issued_at, voided_at, void_reason}`. Never the buyer. 60 in an hour for one address |
| GET `/admin/invoices?q=` | A | by the code, the record number or the name of the shop; in the audit log |

- **A shop gives an invoice, a home a receipt.** The receipt carries the name and the quarter of the home, never its address or a number.
- **Numbers run without a gap for every seller**, from 000001. They are given in the transaction that ends the handover, so a refused one leaves no hole.
- **A sheet never changes.** It keeps the names, the address, the numbers and the prices of its day. What the seller or the buyer changes later is on the next ones.
- **It can become void**: when the receiver says that a handover without a number did not take place, and when the shop gives back the money for portions nobody took. It keeps its number, says so across the page, and the check says so too.
- **The PDF** is drawn by the server when somebody asks for it (`app/invoice`), one A4 page, in Arabic or English: seller, buyer, what, how many, usual price and reduction, delivery, the total in digits and in words, how it was paid, the record number, a place for stamp and signature, and a square that opens `{SITE_URL}/offers.html#receipt={code}`. The font is in the repository, nothing is fetched.
- **The code** has 16 letters and digits without the ones that look alike. Small letters, spaces and dashes do not matter.
- The buyer reads that the shop took the sheet out; the shop reads which of its people it was.
- **Deleting an account** takes the name off its sheets ("—"). Sums and numbers stay, because they are the other side's as well.
- Register and tax number are what the shop typed; nobody checks them. **The sheet is not connected to the tax authority.** What a shop has to register there, and how long sheets have to be kept, is for an accountant and the law firm.
- **The website**: "my invoices" (`offers.html#bills`), one of them (`#bill=ID`), and the check (`#receipt`, without an account). The admin's page is "Invoices". The app has no page for it yet.

### 27.1 Acceptance, added to the list

95. Every handover with a total has exactly one sheet, also when the request is sent twice or the handover arrives later from a phone without a connection.
96. Two handovers of one shop in the same moment get two numbers, one after the other, with none left out.
97. Nobody but the two sides opens a sheet, and a wrong code says nothing about other sheets.
98. Every PDF that leaves the server has its line: the account, the time, the language.

## 28. Messages that arrive at once (added 1 Jan 2027)

Asked for by the owner: a message is there at once, with "is writing", "read" and "online"; it holds many people and a weak network; and everybody can close and open their own chat.

**Messages themselves go over HTTP, as in section 10.** One open line per page only says that there is something new. So nothing is lost when the line breaks: the page asks for what came after the last message it has, and a message that is sent twice has one `client_id` and stands there once.

### 28.1 The line

`GET /live` (WebSocket). The first thing the page sends, within 10 s, is its access token; it is never part of an address.

```ts
// page -> server
{type: "hello", token} {type: "open", conversation_id} {type: "leave"} {type: "typing"} {type: "ping"}
// server -> page
{type: "ready"} {type: "pong"}
{type: "open", conversation_id, online: bool} {type: "refused", conversation_id}
{type: "message", conversation_id, title, message: Message}
{type: "read", conversation_id, read_to} {type: "typing", conversation_id} {type: "online", conversation_id, online}
{type: "refresh", conversation_id}        // how the conversation stands has changed: ask again
{type: "notice", notice: {type, data, created_at}}   // section 29: every notice of the inbox, the moment it is kept
```

| Closed with | Why | The page |
|---|---|---|
| 4401 | the token is not valid, or the session has ended | renews it and comes back, or signs out |
| 4408 | nothing heard for 90 s, or no `hello` | comes back |
| 4429 | too many words (30 in 10 s), or too many new lines from one address | waits longer |
| 1013 | `LIVE_CONNECTIONS` are open (5,000 in each process; 0 switches the line off) | waits longer, and asks as before |
| 1012 | the server stops | comes back after a moment, each page after a different one |

- A word is at most 4,096 characters. "Is writing" is passed on once in 1.5 s at most and disappears by itself.
- Between several servers the news travels through PostgreSQL (`LISTEN`, `NOTIFY` on `lamma_live`): no further service is needed. Only numbers of conversations and people are in it, never a text.
- **Online** means: has the offers page open in front of them. A page that lies in the background for a minute closes its line. There is no "last seen".
- "Read", "is writing" and "online" of a shop are those of the shop. Which of its people it was is not said.
- **Without a line** (an old browser, a network that lets none through, a full server) the page asks every few seconds, as before.

### 28.2 Closing the chat

- `Me`, `Provider` (for its members) `+= { chat_open: bool }`, changed with `PATCH /users/me` and `PATCH /providers/{id}`. Open at the beginning. A home is closed and opened with its person.
- With one side closed, writing answers 403 `CHAT_CLOSED` `{by}`, and opening a new conversation does too. What was written stays and can be read.
- **While something is reserved between the two, both can write**, also with a closed chat: they have to find each other at the handover.
- Whoever has closed their chat is not shown as online.
- Both pages hear of it at once.

### 28.3 The website

What somebody writes stands there at once, with a clock until the server has it, then one tick, then "read". Without a network it waits in the browser for as long as the tab is open (also when the page is loaded again) and goes out in its order as soon as there is one. The switch is in "my messages". The app shows a closed chat and asks every 5 s; the line is not in it yet.

### 28.4 Acceptance, added to the list

99. Nobody hears anything of a conversation they are not part of, neither by opening it nor afterwards, and a suspended or signed-out person hears nothing more.
100. A message that was sent several times stands there once, and what was written without a network arrives in its order.
101. With a closed chat nobody writes, except two people between whom something is reserved.
102. News reach a page that hangs on another server.
103. The button in the e-mail signs in only the person to whose address it went, and only after one press where nobody asked for it.

## 29. Tell me when this shop has something (added 1 Jan 2027)

Asked for by the owner: to hear of it when a shop one likes puts something up, with a greatest distance from 1 to 40 km.

**Only shops, never homes**, so that nobody keeps watch over where somebody lives. Only for people with an account: a visitor does not see the name of a shop.

```ts
Alerts { on: bool, km: 1..40, point: {lat, lng}|null, max_shops: 50,
         shops: [ShopPin + { distance_m: int|null, within: bool }] }      // the newest choice first
```

| Method, path | Who | Body | Answer |
|---|---|---|---|
| GET `/users/me/alerts` | U | | `Alerts`; at the beginning on, 10 km, no point, no shops |
| PATCH `/users/me/alerts` | U | any of `{on, km, point}`; `point: null` takes it away | `Alerts`; 422 outside Syria or outside 1 to 40 |
| PUT, DELETE `/users/me/alerts/shops/{provider_id}` | U | | `Alerts`, the same when it is sent twice; 404 unknown or suspended; 422 a home or my own shop; 403 `BLOCKED`; 409 `FOLLOW_LIMIT` `{max}` |

- **The distance is counted from a point the person puts on the map** (home or work), not from where they are at the moment: a closed page does not know that. Without a point every chosen shop counts as near.
- **The point is kept only roughly**, to about a hundred metres, shown to nobody else, administrators included, and removed with the account. `distance_m` is rounded to a hundred metres for the same reason.
- **A new offer** (also one that goes up after somebody has paid for others, section 23) leaves a note for its shop, and the worker tells the followers a thousand at a time. So putting an offer up takes as long for a shop with many followers as for one with none.
- **The first offer is told at once. What the same shop puts up in the quarter of an hour after that is told together**, in one notice: `shop_news` `{provider_id, listing_id, name, title, count}`. `listing_id` and `title` are those of the newest one; `count` is how many.
- Nobody hears of a shop that is further away than they chose, that is suspended, or with whom they have blocked one another. An offer that is over by the time its turn comes is left out.
- **Every notice, of whatever kind, also goes over the open line (28.1)** once it is kept, with everything it says, so a page needs no request to show it. Also what the worker writes, when it runs as a process of its own.
- With the page closed nothing is sent out: that needs push (the app) or an e-mail service. It waits in the inbox.

### 29.1 The website

- **A bell at the top** for whoever is signed in, with the number of notices they have not seen. It replaces the strip above the list and the number beside the name. `offers.html#news` lists them all, each with its way there, and marks them as seen.
- **"Tell me"** beside the name of the shop: on the page of an offer and on the shop on the map.
- `offers.html#alerts`: on and off, the map with the point and a circle that grows with the slider, and the shops with their distance. A shop that is too far away says so and offers the distance that would reach it.
- `offers.html#shop={provider_id}`: what one shop offers.
- The app shows the notice and opens the offer. Choosing shops is on the website only, so far.

### 29.2 Acceptance, added to the list

104. Whoever is further away than they chose hears nothing, and hears of the next offer after they have moved the point or the slider.
105. Five offers within a quarter of an hour are two notices at most, and none of the five is lost.
106. Nobody is told twice and nobody is left out when the worker stops halfway.
107. Homes cannot be chosen, and no answer of the server holds the point of somebody else.

## 30. Asking in one's own words (added 1 Jan 2027)

Asked for by the owner: help with searching, and answers about the site. **The typing field is off until a key is set** (`AI_PROVIDER`, `AI_MODEL` and the key, `.env.example` section 9) and says "soon" until then. The questions and answers below it are there for everybody, without a key and without an account.

| Method, path | Auth | Request | Response |
|---|---|---|---|
| POST `/ask` | U | `{text: 2-200 characters}` | `{search: Wanted\|null, topics: string[] (max 3)}` |

```ts
Wanted { q: string|null, category: string|null, offer_type: "sale"|"free"|null, governorate: string|null,
         near: boolean, max_price: Money|null, sort: "nearest"|"ending_soon"|"newest"|"discount"|null }
```

- **The machine only sorts, it never answers.** It turns the sentence into filters that `GET /listings` takes, or names answers that were written beforehand (`website/market/help.js`). None of its own words is shown, except the name of a product, which goes into the person's search field. So it can promise nothing, and nobody can talk it into saying anything.
- Both empty: it was not understood. `search` and `topics` may both be filled.
- Only categories, governorates and topics of ours get through; the name of a product has at most 40 characters. If a place is named, `near` is false.
- The names of the topics are in `services/asks.py`. A test keeps them equal to those in `help.js`.
- 501 `FEATURE_OFF` without a key, 503 `SERVICE_UNAVAILABLE` when the service does not answer, 429 `RATE_LIMITED`. Each person and the whole installation have a daily limit, with the same numbers as section 22 and counted apart.
- The service gets the sentence, without e-mail addresses and without numbers of seven digits and more. Nothing about the person, and not where they are. The sentence is neither kept nor written to the log.

### 30.1 On the website

- **"Ask Lamma"** beside the heading of the offers; `offers.html#help` opens it and `#help={topic}` opens one answer. Also from the end of the first page and from the account.
- Words of buttons inside an answer come from `words.js`, so that an answer always says what the button says.
- A wish leads straight to the list. Its filters stand there and can be changed; the highest price is a button that takes itself away. If nothing has that name, the list shows the whole kind and says so.
- `near` asks the browser for the place, as "Near me" does. The list goes on beyond 25 km, and says where that begins.

### 30.2 Acceptance, added to the list

108. Without a key the field is locked, the route answers 501, and every answer can be read, also without an account.
109. Whatever the service answers, only filters and topics of ours reach the page, and no sentence of its own.
110. A phone number and an e-mail address in a question do not leave the server.
111. Every topic the server knows has its answer on the website in both languages.

## 31. Shipping companies (added 1 Jan 2027)

Asked for by the owner: everything ready, and **the button locked** ("soon") until there are companies to work with. `SHIPPING=true` opens it. His rules: the seller says which companies they work with, the customer picks one of them when reserving, either may step back until the company has the goods, and **the customer pays the company's fee, by hand, when it arrives**.

**Who decides what**

| | Who | Until when |
|---|---|---|
| Which companies there are | the administrator, in the admin pages. None is made up, none is in the code | any time; a reservation keeps the company it has |
| Which of them carry this offer | the seller, on the offer | any time; a reservation keeps the company it has |
| Which one brings it, and to where | the customer, when reserving | changes it until the company has the goods |
| To cancel | either side, the seller with a reason | until the company has the goods |
| That the company has it | the seller, with the number on the slip if there is one | |
| That it arrived | the customer | |
| That it came back | the seller | while it is on its way |

**What is paid.** No money passes through Lamma. At the door the customer gives the company two things: its fee, and the price of the goods, which the company brings to the seller. So nobody pays before they have it in their hands, and **an offer with a price can only go with a company that collects for the seller** (`collects`). The fee is between the customer and the company: it is not part of `total_price` and not on the seller's invoice. `fee_same` and `fee_other` are what the company charges from, within one governorate and into another, for information.

```ts
Carrier { id, name_ar, name_en, phone: string|null, governorates: GovernorateCode[], days: 1-14,
          to_door: bool, collects: bool, cold: bool, fee_same: Money|null, fee_other: Money|null }
AdminCarrier = Carrier + { is_on: bool, offers: int, on_the_way: int }

ListingInput += { carriers?: uuid[] (max 20) }
Listing      += { carriers: Carrier[],            // those that can take it today; empty while locked
                  carrier_ids: uuid[]|null }      // what the seller has chosen, for the seller only
Card, Teaser += { ships: bool }
ShippingTo   { carrier_id, governorate, town: 2-80, office: bool = false, name: 2-60, phone,
               address?: { street?, building?, floor?, landmark? } }
POST /claims += { shipping?: ShippingTo }         // instead of delivery
Claim.shipping: { carrier: Carrier, governorate: string|null, town: string|null, office: bool,
                  name: string|null, fee_from: Money|null, sent_at: Ts|null, ref: string|null } | null
Claim.delivery                                    // then the address and the phone, as in section 20, with fee "0"
```

| Method, path | Who | What happens |
|---|---|---|
| GET `/carriers` | U | `{items: Carrier[], mine: uuid[]}`. `mine`: what I chose for my newest offer that is shipped, to begin with. 501 `FEATURE_OFF` while locked |
| PUT `/claims/{id}/shipping` | receiver | `ShippingTo`: another company, another address. 409 `ALREADY_SENT` |
| POST `/claims/{id}/sent` | giver | `{ref?: 0-40}`. The company has it. Sent again, it only corrects the number |
| POST `/claims/{id}/returned` | giver | It came back: the claim is cancelled (`returned`), the units are free again, and it is nobody's fault |
| GET, POST `/admin/carriers` | admin | `{open: bool, items: AdminCarrier[]}`: all of them, also those that are off, and whether shipping is open. Works while locked, so that the companies can be there first; a new one |
| PATCH `/admin/carriers/{id}` | admin | any of its fields, `is_on` among them |

### 31.1 Rules

- **A company can take an offer** when it serves the seller's governorate, `collects` if there is a price, is `cold` for meat, fish, dairy and frozen food, and would arrive before the expiry date: more than `days` days are left. Cooked food is never shipped. A portion somebody paid for (section 23) is not shipped either. Choosing a company that cannot take it: 422 `carriers`. If that changes later, the company is left out of the offer.
- It brings to the governorates it serves. `to_door: false`: only to its office there. With `office: true` the town is enough, otherwise a street or something near it is needed.
- **The seller has 48 hours** from the reservation, or from the first day of the offer, to give it to the company, and no longer than to arrive in time. After that it ends as `not_sent`: units free, both told, no mark against the customer. If the company did get it in time and the seller only says so later, it counts after all within 48 hours, as long as the units are still there.
- **From `sent` on** the goods have left: they no longer count as reserved, the offer can be taken down, and the customer is free for other reservations. Nobody can cancel or change, and there is no number and no QR code to show (409 `ALREADY_SENT` for the giver).
- **The customer says that it arrived** (`POST /claims/{id}/handover`, `attest`). Both have now spoken, so it is complete at once, strength 2, as if the giver had confirmed.
- **Not a word for 7 days**: the handover is written down on the seller's word (strength 1) and the customer is asked. They have 72 hours to say no, and then a person looks into it. Without an answer it stays at strength 1 and counts for nobody's trust.
- **Food that may be unsafe** (section 7): a parcel on its way is cancelled too, and its receiver is warned like everybody who has already collected.
- The home of a seller is not shown to a customer who has it shipped, and a home sees name, door and phone only once it has agreed. Name, address and phone go 48 hours after the end, as in section 20.
- Switching the whole thing off, or one company, stops new choices only. What is reserved or on its way goes on.
- Audit line: `claimed` and `accepted` as before, then `shipping_changed`, `shipped` (company, number on the slip), `returned`. Notice `shipping` `{claim_id, listing_id, title, state: "changed"|"sent"|"returned"|"late"|"ask", company_ar, company_en, ref?}`.

### 31.2 The website

- While locked, the seller's form and the page of an offer show the choice with "soon" beside it, and it cannot be pressed. In the sample as well.
- The seller's form lists the companies, with those that cannot take this offer greyed out and why.
- The customer picks the company, door or office, and sees what will be paid at the door before reserving.
- "My pickups" and "my offers" say who has it now and what comes next. The app shows the claim, and the choice is on the website only, so far.

### 31.3 Acceptance, added to the list

112. While locked nothing can be shipped, on no route, and the choice is visible and cannot be pressed.
113. The fee of a company appears in no total and on no invoice.
114. Until the company has it either side can cancel and the customer can change; afterwards neither can, and the units go back only when the seller says that it came back.
115. A customer who never answers loses nothing, and neither does one whose seller never sent it.
116. An offer with a price is never shipped with a company that does not collect, food that needs cold never with one that does not keep it cold, and nothing with one that would arrive after the date.
117. Nobody but the two of them sees name, address and phone, and 49 hours after the end they are in no table.
