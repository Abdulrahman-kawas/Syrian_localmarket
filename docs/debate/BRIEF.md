# Shared brief — read fully before anything else

Repo: /home/user/Syrian_localmarket (monorepo: backend FastAPI, mobile Expo, admin-web React, functions, infra).
Today: 2026-12-27.

## What the owner asked for (their words, translated from Syrian Arabic, faithful)
1. Two agents debate, fix, and produce a COMPLETE plan with code, maps, everything. A judge rules whether the plan fits the app.
2. Stay OUT of legal topics (a law firm handles that). Do not write legal analysis, ToS, sanctions commentary, licence opinions.
3. A full application that withstands very large numbers of users. Operated in Syria. English AND Arabic.
4. FOOD ONLY. Whoever has food about to spoil sells it at a discount (like Too Good To Go in Germany / Japanese supermarket markdowns, and eBay-like listings).
5. ALSO: whoever has food and is willing to feed others offers a meal; exactly ONE person takes it, comes, picks up, leaves. It must be known who took from whom, so that if something goes wrong they can reconstruct what happened: who gave to whom.
6. The core audience is factories, companies, shops, warehouses, restaurants, "and others and others".
7. After backend and everything is done, work on SPEED. The app must be fast, not slow, and store a very large amount of data.
8. Possibly connect AI later, so add ALL important keys (env placeholders/config), free or paid.
9. Modern maps with "near me" search. If it doesn't work in some country, no problem: show "country not supported" — but the feature must exist.
10. (Added) The whole plan goes into MD files, including the DESIGN. Design must be very easy on the eyes, modern, and express what we do through colour, style, modernity, SYRIA, and EACH GOVERNORATE WITH ITS OWN CHARACTER. Install any tools needed. Most important: NOT the standard colours/look AI tools give everyone. Strong, fast, practical.

## Decisions already fixed (do not re-litigate)
- No in-app payment. Cash at pickup, or free.
- Explicit claim/reservation IS required now (req. 5). This overrides the old BUILD_PROMPT "no remote reservation" rule.
- Keep the stack: FastAPI + PostgreSQL/PostGIS + React Native/Expo + React admin. No rewrite in another language, no microservices.
- Providers (maps, AI, push, storage, email, WhatsApp) sit behind interfaces chosen by env, so nothing is locked to Azure or Google, and everything runs locally with zero keys.

## Facts measured or read in the repo (verified, build on them)
Baseline: 27 backend tests pass, ruff/black clean, mypy has 2 errors (search_service.py:53,108), mobile tsc clean, admin builds.
Backend defects:
- qr_service.confirm reads stock without a row lock -> two confirms can oversell.
- transactions.product_id/seller_id/consumer_id are ON DELETE CASCADE and listings are hard-deleted -> deleting a listing or user ERASES who-gave-to-whom.
- 10-minute pending timeout is documented but never enforced. No endpoint lists a seller's pending scans.
- Only `seller` with a shop can list; only `consumer` can scan. A household cannot offer a meal; discounted_price must be > 0 so free is impossible.
- Seller types are only shop|factory. Seeded categories include cleaning, pharmacy, electronics, factory (not food).
- phone is not unique; verification code has no expiry and no attempt limit; rate limit trusts the first X-Forwarded-For value and lives in process memory; default JWT secret is accepted in production; TrustedHost is "*".
- Search: COUNT(*) + OFFSET on every page; geometry cast to geography per row so the GiST index is unused; ILIKE '%q%' with no trigram index; no Arabic normalisation (أ/ا, ة/ه, ى/ي, tashkeel); no cache.
- Conversation list is N+1; messages are unpaginated; reviews need no completed handover and can be repeated.
- Image upload copies pixels through a Python list inside an async endpoint (blocks the event loop); no pixel-bomb limit.
- Alembic 0001 does create_all from LIVE metadata, so every later migration must cope with a DB already created with the new shape (fresh) AND an old one (upgrade).
- Dates use date.today() (server tz), not Asia/Damascus.
Mobile defects:
- QR scanner is a placeholder with no camera library. QR display is a placeholder. SellerOnboarding is never routed and sends location 0,0. No confirm screen. So the core sell flow cannot be completed in the app at all.
- "My listings" fetches everybody's listings. After restart the user role is lost (hydrate loads only the token; there is no /users/me).
- API error text is read from the wrong field. DELETE 204 crashes on json().
- Language cannot be switched. Many strings are hard-coded English. No photo upload. No offline cache. FlatList feeds without images.
- mobile/assets does not exist though app.config.ts references icons. Expo SDK is 50; current is 58 (Expo Go only runs the latest).
- Map screen uses react-native-maps with no key/config; pins only, no clustering, no viewport search.
Design today: pine green + cream ivory + brass gold. That is exactly the generic AI look the owner rejects.

## Tools available
- Postgres 16 + PostGIS running on localhost:5432, user/password localmarket. DBs: localmarket (dev), lm_a, lm_bench (free to use). venv: backend/.venv (Python 3.12). Node 22. Playwright + Chromium. redis-server binary. npm and PyPI reachable. Map tile hosts are NOT reachable from here.
- CPU: 4 cores. Keep each command under about a minute.
- During the DEBATE phase: read-only on the repo. Write only in this debate/ directory. Do not spawn other agents.

## Requirement 11 (added by the owner while the debate was running, binding)
"Even someone who cannot scan a barcode can generate an instant number that the other person presses, so we know and are sure who took from whom. So: several options."
Meaning: the handover must offer MULTIPLE proof methods, all producing the same custody record with the method stored:
 a) QR scan with the camera.
 b) Live number: one side generates a short-lived number, the other side enters it OR taps the matching number on their own screen (number matching). No camera needed.
 c) A fallback for when one phone is dead/offline.
Decide exactly: which side generates, lifetime, attempts, how the tap variant resists blind guessing, what each method proves and how strong it is. The two people must be identified by their accounts, not by the code alone.
