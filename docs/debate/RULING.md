# RULING

**Verdict: the merged plan fits the app and is approved, with the corrections below.** Backend spine: Agent A. Handover direction, voice and design: Agent B. `CONTRACT.md` settles every interface; it wins over both proposals.

## 1. The owner's requirements

| # | Verdict | Condition |
|---|---|---|
| 1 Debate, complete plan, judge | Met | `docs/PLAN.md` opens with a one-page Arabic summary |
| 2 No legal topics | Met | |
| 3 Very large numbers, Arabic and English | Met on paper | Queries measured at 10M rows; the API itself was never load-tested. Admin must be bilingual too |
| 4 Food only, discounted | Partly | Neither enforced a discount. Now at least 10 %, food categories only, `not_food` report |
| 5 One person per meal, traceable | Met | Better model in 2.6 |
| 6 Factories, warehouses, restaurants | Partly | Neither mock shows the **expiry date**, the first thing a warehouse buyer needs. Staff screens may not be cut: a shared shop login destroys "who gave" |
| 7 Speed, big data | Met on paper | Section 5 tests it |
| 8 All keys | Met | |
| 9 Modern maps, near me, unsupported country | **Failed in both** | With zero keys the owner would have seen a sketch. Fixed in 2.10 |
| 10 MD files, Syrian design | Met | Section 3 |
| 11 Several proof methods | Met | After closing a hole neither saw, 2.3 |

**Missing from both:** real map tiles on day one; a demo data set (an empty app cannot be judged); stacked pins (ten offers from one shop drew ten pins on one point); two name fields ("first word" of عبد الرحمن is عبد); expiry date on rows; the tile-to-typing hole.

## 2. Open conflicts, decided

1. **Direction** (both now agree): receiver shows, giver finishes. No swapped mode; if the giver's phone is dead, the receiver uses `attest`.
2. **Six or nine tiles** (they swapped): **nine**, 3 x 3, 120 dp each. One tile per first digit, so no decoy choice can leak the answer, and pictures never move. Six wins only on size, and nine already passes 104 dp.
3. **Where the number lives** (they swapped): computed on the receiver's phone, 60 s steps, ±2 accepted; the server pins it 120 s for tapping. **New rule:** showing tiles closes typing for that step. A plain merge lets a giver tap once, then type five other tiles: 67 % success. With the rule, 11 %.
4. **Tap strength** (agreed): 2. QR 3 when fresh, 2 when stale. Typed 3 online, 2 synced. Pickup code 2. Attest 1, then 2.
5. **Tries:** tap 1; typing 5; pickup code 5 then 15 min lock, 10 then closed. One keypad: 4 digits live, 6 digits pickup code.
6. **Copies and batches:** both dropped. One listing with N portions, `unit_no` unique per portion. One card, one chain, no duplicate rows, and "who else took it" comes free.
7. **Household approval:** required, because it also proves the giver is awake; 15 min, or 120 when pickup is over 2 h away. A household may switch on instant acceptance only for a landmark. Two silences pause the listing.
8. **Holds** (they swapped): free 60 min (giver 30 to 180) from acceptance or window start; sale until pickup ends, at most 24 h. A held meal feeds nobody; a buyer expects "محفوظة إلك لـ 8:30".
9. **No-shows** (they swapped): third in 30 days pauses free claims 7 days. Two is too harsh for bad networks. Cancelling never counts; three cancellations after an address was released, in 24 h, pause home claims 24 h.
10. **Map:** one engine, `maplibre-gl` in a DOM component, for phone and admin, plus B's sketch map when offline or without tiles. Default source OpenFreeMap: no key, commercial use allowed ([project page](https://github.com/hyperknot/openfreemap)); its hosts are blocked here, so nobody has seen it render yet. Own `z/x/y` tiles later through the same setting. Native MapLibre postponed.
11. **20-hour cooldown:** on, but soft: a person who collected today waits until a meal is 30 min old. Spreads food, wastes none, one setting turns it off.
12. **Household distance** (they swapped): 500 m grid and 500 m rounding everywhere. One rule, no village list.
13. **Phones:** businesses public, people opt in per claim.
14. **Boundaries:** geoBoundaries. I checked: Majdal Shams, Masada and Fiq fall in Quneitra; Jableh and Tartus port need the 5 km tolerance.
15. **Illness:** only a completed taker can report it; freeze and a neutral "do not eat it yet" message go out **at once**. A sick person at 3 a.m. outweighs a false alarm that an admin can clear.
16. **Currency:** new pounds only, with the "250?" question.
17. **Name:** working name فرصة / Forsa from one setting; سكبة names the free meal.
18. **Accounts:** one verified account per phone; WhatsApp proof beats e-mail proof.

## 3. The design

**It passes.** Stone courses, full-width rows, no cards, shadows or gradients, and food drawings instead of stock icons: this does not look like the standard AI product, and it is fast for the same reason. The three home screens read as three places. But it is not yet *restful*, and Syria mostly stops at the header. Binding corrections:

1. **Feed drawings are too loud.** Tiled bread, tomatoes and okra are wallpaper. One subject on one flat ground, at most five colours, like the mujaddara plate. In dark theme images are dimmed 15 %.
2. **The joint appears in three places only:** header edge, claim button, handover. In rows and on the detail photo it looks like a bite, leaves a visible sliver, and costs a mask per row. Straight edges there.
3. **Damascus is indigo**, the most common AI colour, on the screen the owner opens first. Use tile cobalt: `a #1F4E96`, `m #4470B4`, `aDark #A3C0F2`, `b` unchanged. I ran the contrast script on `a`: 0 failures; `m` carries white at 4.97.
4. **Rows need two facts:** a discount tag (`-52%`) beside the old price, and the expiry date when it is within 14 days. On the detail screen expiry is the first line.
5. **Governorates beyond the header:** the picker with all 14 motif tiles, a thin motif band on the detail and the receipt, the signature dish in empty states, map pins (sale `a`, sakbeh `b`).
6. **Tiles are mirrored** in both mocks (3 2 1) while the keypad is not. Both run left to right.
7. **"مسح" on the keypad also means "scan".** Use an erase icon, label "محو".
8. **Gender:** the app does not know it. "سامية وصلت؟" becomes "الاستلام: سامية"; "موبايلها طافي" becomes "الموبايل طافي".
9. **Show screen:** number panel at most 220 dp, QR at least 220 dp on white, full brightness, screen kept awake.
10. **Header** at most 112 dp, collapsing to 56 on scroll, so four rows fit at 360 x 640.
11. The account icon reads as a chair. Draw a person.
12. Weight 700 only for governorate name, price and live number. Text at 130 % must not clip.
13. **Map** uses our style from the stone tokens, labels `name:ar` first, not the provider's colours.
14. **Admin** uses the same stone shell with basalt accents; governorate colour only as a tag.

## 4. Cut or postponed

**Not in v1:** reviews, "tell me when free", nearby alerts, AI drafting, in-app routing, external geocoding, native MapLibre, Meta WhatsApp and FCM adapters, signed external anchor, door QR, delivery, subscriptions, chart-heavy admin. Keys stay in `.env.example`; no dead buttons. The certificate-pinning plugin is removed until a real pin exists.

**Order of truth.** Finish this flow first, end to end, before anything else: *sign up, post a sakbeh, claim, accept, hand over by tap, typing, QR, pickup code and attest, trace it in the admin.* Then feed and map, then business and staff, then messages, then the rest.

If time runs short, drop in this order: sketch-map place names, S3 adapter, admin category counts, "same as yesterday". Nothing else may be dropped.

## 5. Acceptance checklist

**Backend**
1. `ruff check .`, `black --check .`, `mypy .`, `pytest` pass, with Postgres present and no skipped integration tests.
2. An empty database and one at today's revision `0002_user_location` with rows both reach head; schemas are identical; old transactions appear as `legacy` events.
3. 64 parallel claims on a free listing with `quantity: 1`: one 201, 63 `ALREADY_TAKEN`. With `quantity: 12`: twelve 201, `unit_no` 1 to 12.
4. All section 9 vectors pass in Python.
5. Each proof method finishes a claim with the strength in the contract; wrong person, wrong claim and non-member get the stated codes.
6. After `ready` tiles, typing another tile burns the tap; a second try gives `TAP_DISABLED`. Tiles without a heartbeat for 25 s: `receiver_absent`.
7. `accept_by`, hold, grace, no-show and cancel pauses, each tested with a moved clock and with the worker stopped.
8. Offline sync: every cell of the 8.5 table.
9. A household's exact point appears in no response before acceptance (test scans raw JSON of feed, map, detail, claim, provider).
10. Deleting a listing or a user leaves the trace complete; UPDATE and DELETE on custody rows fail; `chain_valid` turns false in a tampered copy.
11. `ill` freezes and notifies takers in the same request.
12. Coverage: Majdal Shams, Jableh and Tartus port supported; Beirut, Gaziantep and Berlin not, with names.
13. `أرز`, `ارز` and `رُز` searches find the expected rows; `رز` works.
14. Production start with a default or missing secret exits non-zero, naming the variable.
15. Load script, 300,000 live listings, 32 clients, 60 s, feed 80 % and map 20 %: 0 errors, at least 150 requests/s, p95 at most 250 ms. Feed page of 20 at most 15 KB gzipped. Report the real numbers.
16. `docker compose config` valid with db, api, worker, admin; demo command fills all 14 governorates.

**Mobile**

17. `npm ci`, `lint`, `typecheck`, `test`, `npx expo-doctor` and `npx expo export` for web and android pass on SDK 58. Section 9 vectors pass in TypeScript.
18. In Chromium at 360 x 640, two browser profiles as ليلى and سامية complete the flow against the real API with tap, typing, pasted QR text (development builds only), pickup code and attest.
19. Receiver offline: number and QR still show. Giver offline: finish is queued and syncs, shown as unconfirmed until then.
20. Arabic and English switch without restart; layout mirrors; tiles, keypad, QR and digits do not. No untranslated string (a test compares key sets).
21. Screenshots of home in all 14 governorates, light and dark, plus every corrected screen of section 3, at text scale 1.0 and 1.3: nothing clipped.
22. `grep` finds no `react-native-maps`, no gradient, no shadow, no emoji, no `left:`/`right:` styles outside the lint exceptions, no colour outside the token files.
23. Map: clusters, places, sheet, "not supported" screen for Berlin, sketch map with tiles blocked.
24. Second start with the API down shows the last feed and my appointments. App icon, splash and `eas.json` exist.

**Admin**

25. Build, lint and tests pass; both languages. Searching a record number shows from, to, staff member, method, strength, failed tries and every other taker on one screen.
26. Freeze, warn, all-clear, suspend and job retry work and appear in the audit log.

**Docs**

27. `README.md` (English and Arabic) starts the whole system from a clean clone; I will follow it literally.
28. `docs/`: PLAN, CONTRACT, ARCHITECTURE, DATA_MODEL, API, SECURITY, OPERATIONS (backup and restore, tried once), PERFORMANCE (measured numbers), DESIGN, SCREENS, MOBILE, MAPS. Old plan files move to `docs/archive/`. No legal text, and no claim that something untested works.

## 6. Only the owner can decide (defaults set)

App name (فرصة / Forsa) · how sign-up codes travel: SMTP e-mail by default, WhatsApp needs an account · where it is hosted · how long contact details stay in the custody record (default: kept) · two locals per governorate to approve its motif, colour and dish before launch.
