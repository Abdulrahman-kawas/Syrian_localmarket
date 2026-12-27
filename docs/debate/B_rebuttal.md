# Agent B: rebuttal

## 1. I concede

- **Data, search, custody, migrations, worker:** A's sections 2 to 4 and 6 stand, except as below.
- **Nine tiles, not six.** I drew them at 360×640 and they fit (`B_tiles9.png`). First digits 1 to 9 each appear once, in keypad order, so all nine pictures always sit in the same place.
- **My tap flow had a bug:** the number could roll over while the giver was looking. Tapping now uses A's server session, which pins one number for 120 s, with A's fixed decoys.
- **Signed QR.** The giver's app can verify it offline; mine could only queue. I append the live number inside it: fresh number = strength 3; signature only (a forwarded screenshot) = 2, "by delegate".
- **A's numbers** for holds, 10-minute grace, three no-shows, typing limits and pickup-code locks. My half-miss rule goes.
- **`copies`:** my form gains "كم وجبة؟" for a kitchen with 12 meals.
- **Map tiles as `z/x/y`.**
- **Illness messages:** my automatic message let one false report ruin a bakery. Now the freeze is automatic; messaging takers needs an admin, or a second report.
- **`سكبة` cannot name both the app and the free tag.** It stays the tag.
- Door QR is dropped; `attest` covers it.

## 2. I object

**a. Any verified stranger can harvest home addresses.** A's claim returns `pickup {lat,lng,address_note,phone}` immediately, and cancelling is free "any time". Claim, copy, cancel, repeat. One live hold does not stop it.
*Replace:* household claims start with `accepted_at: null` and `pickup: null` until the giver taps `أهلا وسهلا`. Three cancellations after an address was released in 24 h pause claiming.

**b. The default live number needs the wrong phone online.** A's own table says "both online", and the receiver must act. She may have no data in the street. The number should be computed on her phone, and the giver should finish.

**c. Hoarding is not stopped.** One *live* hold lets a person collect, claim and collect all day. *Replace:* 20 h after a free pickup, waived once a meal has sat 60 minutes.

**d. Copies break the feed and the claim.** Twelve copies fill the first screen with one kitchen, and tapping a taken copy says `ALREADY_TAKEN` while eleven remain. *Replace:* one card per batch; claim by `batch_id`.

**e. Natural Earth fails in Quneitra.** I tested points today: Quneitra city returns governorate "UNDOF", while Majdal Shams, Masada and Fiq return country "Israel", so the app would tell people there their country is unsupported. A checked names, not positions. Use OCHA or OSM polygons.

**f. Currency evidence is stale.** A cites January. Old notes stopped being legal tender on 31 July 2026. Showing both prices now creates the hundredfold mistake; use `legacy_factor` only to question typed prices.

**g. `receiver.no_show_count` and `receiver.phone` go to a household.** The first shames; the system already enforces it. The second gives a woman's number to a stranger.

**Missing from A's contract**

| Where | Needed |
|---|---|
| `Claim` | `accept_by`, `accepted_at`, `cancel_free_until`; receiver only: `live_key`, `live_step_s` |
| New claim calls | `POST /claims/{id}/accept`, `/decline`; `/arrived` (receiver's heartbeat, returns pinned number); `/giver-absent`; `/share-phone {on}` |
| `POST /claims` | accept `batch_id` |
| `POST /claims/{id}/report` | `{kind: smell\|mould\|ill\|other, note, media_ids}` |
| `POST /listings`, `Listing` | `cooked_at`, `unit_label`, `max_per_person`, `pickup_place: door\|landmark` |
| `Card` (and `MapItem`) | `location_exact`, `batch_available`, `is_watching` |
| New | `POST`/`DELETE /listings/{id}/watch`; `GET /providers/{id}/members` |
| `/categories` | `price_hint_max` |
| `Me` | `notify_nearby`, `quiet_from`, `quiet_to`, `free_available_at` |
| Admin | `batch_id` on `/admin/custody`; `POST /admin/batches/{id}/freeze`, `/warn`; `released_address`, failed proofs and `distance_m` in events |
| Codes | `FREE_COOLDOWN`, `AWAITING_GIVER`, `GIVER_SILENT` |

## 3. Open conflicts

Settled by my concessions: nine tiles with pictures; A's hold and no-show numbers, with the clock starting at acceptance.

| Issue | Me | A | Best case for me | Best case for A |
|---|---|---|---|---|
| Who shows, who finishes | Receiver shows; giver finishes. Swap available | Giver shows by default; receiver finishes | Works if she is offline, old, or cannot read; finishing coincides with giving the food | Her own tap is her acknowledgement, and a giver cannot fake it alone. Real advantage |
| Where the number lives | Phone computes it from `live_key`; server session pins it for tapping | Server sessions only | Showing it needs no network | Simpler; no clocks. A phone reset by a power cut has a wrong clock (then use QR or pickup code) |
| Tap strength | 2 | 3 | A 1-in-9 guess is not equal to a signature | Both accounts did act within 120 s |
| Household approval | Exclusive hold, 15 min to accept, silence is no fault of the receiver | Instant | Objection (a) | One step less; a giver in a power cut delays a meal |
| Free cooldown | 20 h, waived after 60 min | None | Stops hoarding, wastes nothing | A large family may need two meals |
| Household distance | A's 150 m grid in cities, 500 m in villages; "حوالي" shown | 150 m everywhere | In a village one cell can be one house | One rule; more useful distances |
| Phone numbers | Businesses public; people opt in per claim | Both sides see both | Safety, especially for women | When data drops, a call still works |
| Staff | A's members; receivers see the business, admins see the person | Name shown to receiver | Protects a shop worker | Accountability is immediate |
| Tiles on the wire | `z/x/y`, by any server | Static files | One file on disk is easier to update | Plain files need no extra process |
| Expo Go map | `maplibre-gl` in a DOM component; sketch map when offline | Not addressed | The owner will open Expo Go first | One engine is less to maintain |
| Currency | New pounds only | May show both | Old notes are dead | People may still think in old pounds |
| Illness | Automatic freeze, reviewed warning, "who else took it" | Free-text complaint | It is the reason for the custody chain | False reports hurt a business |
| Notify when free | Yes | Absent | Expired holds otherwise reach nobody | More pushes |
| App name | Working name **فرصة / Forsa** (already in `DESIGN_SYSTEM.md`), one constant; `سكبة` is the free tag | None | Fits factories and homes | `سكبة` is more distinctive |

## 4. Build order

**Mobile**
1. SDK 58 shell, theme, fonts, ablaq row, live Arabic/English.
2. Sign-in, `Me`, session refresh.
3. Feed and detail with SQLite cache.
4. Post form (sale, then sakbeh, `copies`), photo, outbox.
5. Claim, accept, `مواعيدي`.
6. Handover: show screen, tap, typing, QR, pickup code, attest, queue.
7. Report, cancel, giver absent, watch.
8. Map: sketch, then MapLibre, clusters, not-supported state.
9. Business profile and staff, local notifications, inbox, push.
10. Chat, reviews, settings.

**Admin web**
1. Login and shell. 2. Incident trace with batch takers. 3. Reports queue, freeze and warn. 4. People, businesses, listings. 5. Overview and worker health. 6. Categories, regions, log.

**Cut first, in this order:** reviews; "repeat yesterday"; sketch-map place names; nearby push; staff screens (API stays); native MapLibre (the DOM map serves everyone); admin categories page.
**Never cut:** tap, typing, QR, pickup code, attest; address release; offline appointments; Arabic layout; incident trace.
