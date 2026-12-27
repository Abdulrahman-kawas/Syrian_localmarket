# Rebuttal A → B

**[M]** = measured today. B's handover direction beats mine; I adopt it.

## 1. I concede

| B is right that… | What changes in my schema / API |
|---|---|
| **Receiver shows, giver finishes.** My server session failed whenever the receiver was offline. | Drop `handover_sessions` and both `/live-number` endpoints. The receiver's `Claim` gains `live_key`, derived from `PROOF_PEPPER`, never stored by us. |
| 4 digits, 6 picture tiles, one try, **tap = strength 2** | `GET /claims/{id}/tiles` (giver only) → `{tiles:[6 numbers], expires_in}`, first digits all different so each has its own picture |
| 150 m can isolate one house in a village | Household `geo` snaps to a fixed 500 m grid; `distance_m` rounds to 500 for households |
| Phone numbers stay hidden until their owner shares | `share_phone` on listing and claim, default false for people, true for businesses |
| Natural Earth boundaries are wrong | **[M]** Against geoBoundaries (all 14, Quneitra 1,719 km²), Natural Earth puts 9.4% of land points in the wrong or no governorate. I switch, adding "nearest within 5 km": a point at coastal Jableh fell outside the outline. |
| Old notes are dead; dual prices are obsolete | Drop `legacy_factor`; `/categories` carries `usual_price_max` for B's "did you mean 250?" question |
| "Who else took from this batch" is essential | `batch_id` NOT NULL (defaults to own id); custody search by batch returns `co_takers`; `listings.frozen_at` |
| Place, cooked-at, unit, limit per person, record number, "tell me if it frees up" | `handover_place` (`door`/`landmark`), `cooked_at`, `unit_label`, `max_per_claim`, `claims.record_no` UNIQUE, `listing_watchers`, `PUT/DELETE /listings/{id}/watch` |
| Up to 300 points beat clusters at any zoom | `/map` returns items whenever the viewport holds ≤ 300 |

## 2. I object

**The live number breaks in the field as written. Four repairs:**
1. **It changes mid-look.** With 8 seconds to compare, a 60 s step rolls over 13% of the time **[M, simulated]**. With one try, an honest giver burns it. *Repair:* opening the tiles pins the receiver's number for 45 s.
2. **Cheap phones have wrong clocks.** Two minutes off shows a number the server never offers. *Repair:* the app keeps the offset from `server_time`; tiles use the step the receiver's phone reports; offline codes accept ±2 steps.
3. **Fake numbers must not change on refresh.** B does not say. If random, two refreshes expose the real one 99.7% of the time **[M]**. *Repair:* derive all six from the claim and step.
4. **10 seconds is too tight for 3G.** *Repair:* heartbeat every 4 s, valid for 30 s, kept in an unlogged table.

**The QR should carry my signature and B's live code together.** An offline giver cannot check B's code alone, but can verify my signature at the door. B's live code then shows it was fresh, not a forwarded screenshot ("by delegate", strength 2), and dates a late proof without trusting the giver's clock. Both fit: 165 characters, QR version 9 **[M]**.

**Holding a sakbeh until its window ends wastes the meal.** Windows run up to 24 hours, so one no-show keeps the food from everybody until it spoils. This is B's most serious flaw.

**Counting late cancellation as half a miss** teaches people not to cancel.

**"Same device counts as one person"** punishes families sharing a phone. Record it only.

**A printed door QR proves nothing** once photographed. Strength 1, not in version one.

**The header "34 offers around you, 6 closing soon"** is the count that costs 120–274 ms today **[M]**. Use `nearby:{count, capped, closing_soon}` from the first 100 nearest rows, shown as "99+".

**One PMTiles file:** MapLibre's docs, which B cites, say PMTiles "do not support offline pack downloads or caching" (checked in their source). Same data unpacked to `z/x/y` solves it. B's three engines and sketch map stand.

## 3. Conflicts for the judge

| Issue | A | B | Best case for A | Best case for B |
|---|---|---|---|---|
| Who shows, who finishes | **Agreed: B** | Receiver shows, giver finishes | Either side may start, if one phone struggles | One rule; works with receiver offline |
| Tiles | **Agreed: B**, 6 with pictures | 6 | 9 cuts blind luck to 11% from 17% | Bigger targets, readable without reading |
| Where the code is made | **Agreed: B**, with the four repairs | Phone, time-stepped | Server sessions have no clock problem | Survives no network |
| Tap strength | **Agreed: 2** | 2 | Both were online together | 1 in 6 is luck, not proof |
| Household approval | Only when the place is the home door; a landmark is held instantly | Always, 15 min | Pushes may not arrive; each silent giver costs 15 minutes | Nobody's address goes out while they are away or unwilling |
| Hold, free | 60 min from acceptance or window start; giver may set 30–180 | Until window ends + 15 min | A no-show still leaves time for someone else to eat | People walk, buses are late |
| Hold, sale | **Agreed: B**, until pickup ends, max 24 h | Until closing | Shorter holds resell sooner | What shoppers expect |
| No-shows | **B's number**: second in 30 days pauses free claims 7 days. Cancelling never counts. | Same, plus half-misses | Cancelling frees food | Late cancelling still hurts the giver |
| 20 h between sakbehs | Configurable, **off** at launch | On, waived after 60 min | Refusing hungry people on a guess about demand | Spreads scarce meals fairly |
| Household distance | **Agreed: B**, 500 m | 500 m | 150 m is more useful on foot | One house per cell in villages |
| Phone | **Agreed: B** | Owner's switch | A call works when data does not | Home cooks need control |
| Staff | **Agreed** | Same | Record the person, not the shop | Same |
| Map files | `z/x/y` | One PMTiles file | Cacheable, works offline | One file to upload, not ~100,000 (estimate) |
| Expo Go map | **Agreed: B** | `maplibre-gl` in a web component | Slow on cheap phones, untested | Lets the owner test without a build |
| Currency | **Agreed: B** | New pounds plus a price question | Some still speak in old pounds | Old notes no longer exist |
| Illness report | Freeze and warn at once, **but** only from someone with a completed handover in that batch, in neutral words, with an all-clear | Any illness report | A rival could kill a 400-box lot in one tap | Minutes matter if food is bad |
| Notify when free | Five people at a time, in order | Not specified | 500 pings for one meal make 499 losers | Pinging everyone fills it fastest |
| App name | "Sakbeh" for the free meal; app name is the owner's choice, read from config | Sakbeh for everything | Core audience is factories and shops; the word means a neighbour's plate | One word, one story, truly Syrian |

If approval stays, `awaiting_giver` must sit inside `ux_free_one_winner`, or it brings back two winners.

## 4. Backend build order

1. Freeze migration 0001; CI tests fresh and old databases.
2. New schema, food categories, governorate polygons.
3. Claim, accept, cancel, expire, custody chain, concurrency tests.
4. All five proofs, offline sync.
5. Accounts: unique phone, expiring codes, refresh tokens, `/users/me`, startup checks, shared rate limits.
6. Listings, feed, Arabic search, map, coverage.
7. Worker with jobs; remove `functions/`.
8. Images.
9. Admin trace, batch freeze and warning, disputes.
10. Chat repairs; inbox.
11. Adapters: SMTP, Expo/FCM push, S3, WhatsApp.
12. Load test of the whole API.
13. Watchers, reviews by claim, external geocoding and routing, AI draft, hourly signed anchor.

**Cut first, in this order:** AI draft, external routing and geocoding (the no-key fallbacks stay), reviews, watchers, WhatsApp. Keys stay in `.env.example` regardless.
**Never cut:** steps 1–5, admin trace.
