# Agent B: Field & Design proposal

Files beside this one: `B_mock.png` / `B_mock.html` (10 screens + 14 governorates), `B_tokens.json`, `B_contrast.mjs` (re-runnable), `B_art.mjs` (motif and pictogram paths, ready to port).
**[V]** = checked today. **[A]** = assumption. Unmarked = my decision.

**The idea in one line:** Syrians already have a word for giving a neighbour a plate: **السكبة**. It is documented as a custom between equals, not charity, and as one that cuts waste [V, SANA / Erem / Enab Baladi]. So free meals are called *sakbeh*, never "free", "donation" or "needy". Proposed product name: **سكبة / Sakbeh** (the owner may rename it).

## 1. Users and flows

**Users.** Baker or restaurant at closing; warehouse or factory with pallets; household cook; anyone collecting. Every flow below is counted in taps.

**A. Business posts discounted stock: 6 taps, target under 30 s**
1. `اعرض`: camera opens at once. Shoot (or skip; the category drawing is used at 0 KB).
2. Tap category (its name becomes the title).
3. Type the usual price; tap `−30 / −50 / −70`.
4. Quantity stepper; tap "until" (`ساعة / لآخر الدوام / بكرا`).
5. `نزّلها`.

Tomorrow it is **2 taps**: "نفس مبارح" copies yesterday with new times. Warehouse lots add unit ("صندوق 12 كغ"), expiry date and max per person. Offline, the post waits in an outbox marked "رح تنزل لما ترجع الشبكة".
Price guard: Syria dropped two zeros on 1 Jan 2026 and old notes stopped being legal tender on 31 Jul 2026 [V]. People will still type 25000 for 250. If a price is far above its category's range we ask once: "قصدك 250 ليرة جديدة؟".

**B. Household offers a sakbeh.** Same form without price: portions, ingredient chips (nuts, milk, egg, meat, fish), cooked-at time, pickup window (max 24 h), handing-over place: "عالباب" or "عند علامة قريبة" (default).

**C. Claiming. Exactly one winner.** The first tap the server accepts wins. A partial unique index allows one open claim per sakbeh; everybody else sees "سبقك حدا" and a "خبّرني إذا فضيت" button.
- Business: auto-accepted; quantity held until closing time.
- Household: the winner holds it exclusively, and the giver has 15 minutes to tap `أهلا وسهلا`. Only then is the address released. No answer: the claim lapses with no strike, and the sakbeh reopens.
- The giver sees a first name and a completed-pickup count. **There is no "why do you need it" field, no photo, and no list of applicants to choose from.** Choosing between poor people is humiliating.

**D. Handover (Requirement 11).** One rule: **the receiver shows, the giver finishes.** The person collecting never chooses a method and presses nothing.

| Moment | Receiver sees | Giver sees |
|---|---|---|
| Accepted | Address, time, and a 6-digit paper number "اكتبه أو ابعته للي رح يجي عنك" | Name, time, reminder |
| Arrives, opens `مواعيدي` | One screen: picture + **4 huge digits** + QR + 60 s course | "سامية وصلت؟" + **6 big tiles**, each a picture and a number |
| Giver taps the match | Two stones lock: من ليلى / إلى سامية | The same screen |
| Later | "في شي غلط؟" for 48 h | Same |

Alternatives sit one tap under the tiles: `صوّر المربّع`, `اكتب الرقم`, `موبايلها طافي`. The app opens on whichever method worked last. The picture is derived from the first digit, so someone who cannot read matches tomato to tomato.

| Method | How it works | Lifetime / attempts | What it proves | Strength |
|---|---|---|---|---|
| QR | Giver scans; QR carries claim id + 80-bit live code | 60 s step, previous step accepted | Giver's account + receiver's phone, same place in practice | 3 |
| Typed live number | Giver types the 4 digits | Same; 5 wrong, then typing closes for that claim | Same; blind guess 5 in 10,000 | 3 |
| Tap to match | Giver taps 1 of 6 | **One try.** Wrong: tiles vanish for that claim, receiver is told, typing or QR only | Both sessions live together; blind guess 1 in 6 | 2 |
| Paper number | Giver types the 6 digits given at acceptance | One use; 5 tries | Receiver, or someone they sent, knows the secret | 2, "by delegate" |
| No proof | One side declares; the other confirms when back online | 24 h to answer | One account's word, then two | 1, becomes 2 |

- **Blind tapping:** tiles exist only while the receiver's handover screen has been heard from in the last 10 seconds. A giver cannot close a claim for someone who never came.
- **Identity:** the code never identifies anybody. Both people are logged in; the code only works inside that one claim, for those two accounts. No method proves which *body* stood at the door, and we will say so in the admin.
- **Offline receiver:** the number and QR are computed on the phone from a per-claim key saved at acceptance (HMAC, time-stepped). Typing and QR still work; tapping is off.
- **Offline giver:** the scan or number is queued with device time and an idempotency id. The screen says "انحفظ، بيتأكّد لما ترجع الشبكة" in grey, *not* the locked stones. If verification fails later, both sides are asked to confirm.
- **Giver's phone dead:** `اعكس`. The receiver finishes by scanning the business's printed door QR, or declares, and the giver confirms later.
- Every method writes the same custody record: claim, giver account **and the staff member's account**, receiver account, quantity, method, strength, both times, server time, delegate yes/no.

**E. When it goes wrong**

| Case | Rule |
|---|---|
| Late cancellation | Free until 30 min before the window ends; later counts as half a miss |
| Receiver no-show | Released 15 min after window end. First miss never counts. Two in 30 days: no sakbeh for 7 days; buying still works |
| Giver not there | Receiver taps "وصلت وما لقيت حدا" (time and rough distance saved). Two: account hidden pending admin |
| Wrong person | No code and no paper number: do not hand over. Admin sees every failed attempt |
| Hoarding | One open sakbeh per person; 20 h between collected sakbehs, **waived if a meal sat 60 min unclaimed** (waste is worse). Same device or phone counts as one person |
| Fake offers | New givers: 2 live sakbehs until the first completed handover |
| Bad food | `في شي غلط` → smell / mould / **somebody is ill**. "Ill" freezes the listing and messages everyone who took from the same batch: "لا تاكلوا منها" |

## 2. Who learns what

| | Before claim | After acceptance | After handover | Admin only |
|---|---|---|---|---|
| Receiver about a business | Name, address, phone, rating | Same | Same | Staff member who handed over |
| Receiver about a household | "من بيت بباب توما", "حوالي 500 م" | First name, exact pin, landmark note, chat | First name; pin removed from the UI after 48 h | Full name, phone |
| Giver about a receiver | Nothing | First name, completed count | First name | Full name, phone, devices |
| Both | | In-app chat; phone number only if its owner switches it on | Record number, time, method | Failed attempts, rough distances, IPs, reports, chat (opening it is logged with a reason) |

Household distance is computed from a **snapped point and rounded to 500 m**, on the server. Snapping only the pin and returning the true distance lets three requests find the front door.

## 3. Screens

**One account, both roles.** The `consumer | seller` split goes. Everyone can take and give; a business is a profile on the account, with staff members. A baker is also a neighbour.

**Mobile, 5 tabs:** `قريب` (list and map are two views of one screen with shared filters) · `مواعيدي` (taking and giving, next one first) · `اعرض` · `رسايل` · `حسابي`.
Stack screens: listing, claim status, handover (show / finish / done), post form, my listings, business profile and staff, door QR, report, notifications, phone sign-in and code, settings (language, theme, digits, data saver, governorate).
Browsing needs no account; sign-in appears at the first claim or offer.

**Admin web:** overview (stuck handovers, reports, freezes) · **incident trace** · reports queue · people and businesses · listings · handovers · categories and regions · admin log.
**Incident trace:** one search box takes a record number, phone, name or listing. Result: a vertical timeline (posted, claimed, address released, number shown, wrong tries, handed over, reported) with من / إلى on two sides, proof method and strength, **every other person who took from the same batch**, and three buttons: freeze batch, warn takers, export.

| Works offline | Needs the network, and says so |
|---|---|
| Last feed (200 rows, with "آخر تحديث 6:10"), opened listings | Claiming ("ما فينا نحجز بلا شبكة"): only the server can pick one winner |
| My appointments with address and landmark | Releasing an address |
| Showing live number and QR; queuing a finish | Tap to match |
| Post drafts with photo; language, theme, schematic map | Search beyond the cache |

Storage: `expo-sqlite` for cache and outbox; per-claim keys in `expo-secure-store`.

## 4. Map

**Decision: MapLibre, one style JSON, vector tiles of Syria we host ourselves (one PMTiles file). No key.**

| Where | Engine | Status |
|---|---|---|
| Installed app | `@maplibre/maplibre-react-native` 11.5.2 | [V] peers `expo >=54, react-native >=0.80`; ships Android library 13.6.1, OpenGL; PMTiles in native since 11.8 |
| Expo Go, Expo web, admin web | `maplibre-gl` 6.23.1 in one `'use dom'` component | [V] DOM components support Expo Go; JS 271 KB gzipped plus worker. [A] WebGL in that WebView on a cheap phone: first thing I test |
| No tiles, no network, data saver, zero config | **الكروكي**: SVG distance rings with pins at true bearing and distance, plus names of nearby places | Ours; 0 KB network |

`react-native-maps` is rejected: Android builds need a Google key [A].
- **Arabic labels:** style prefers `name:ar`, then `name`. Glyphs self-hosted. The web engine needs the RTL plugin (`@mapbox/mapbox-gl-rtl-text` 1.0.0 [V]).
- **Clustering:** the server returns at most 300 points for the viewport, or grid counts above that; the engine's own GeoJSON clustering does the rest. Clusters are stacked stones with a number. Household pins sit on the snapped point.
- **Near me:** 500 m / 1 / 3 / 10 km. Without permission: pick governorate, then area. Nobody is blocked by the permission dialog.
- **Country not supported:** decided from coordinates against a server list (default `SY`), never from IP. The screen reads "الخريطة لسا ما وصلت لبلدك" with `تصفّح سوريا`.
- **Border data trap [V]:** Natural Earth draws Quneitra at 248 km² and splits off a separate buffer strip; the governorate is about 1,860 km² [A, from memory]. We must use OCHA/OSM governorate polygons, or listings there get no governorate.

**SDK 50 → 58:** do not climb eight versions. Start from `expo-template-default@sdk-58` and port screens; they are being rewritten anyway. Pins [V]: expo 58.1.5, React 19.3.0, React Native 0.88.2, reanimated 4.7.1 + worklets 0.13.3, screens 4.31, svg 15.16.0, camera 58.0.15, sqlite 58.0.20, flash-list 2.3.2, TypeScript 6.0. Android minimum is SDK 24, Android 7 [V]. New Architecture only. Drop direct `@react-navigation/*`, `react-native-maps`, `@expo/vector-icons`. **Remove the certificate-pinning plugin until a real pin exists**: today's placeholder would block every API call in a release build. Push and native maps need a development build; the rest should run in Expo Go [A].

## 5. Design system: "أبلق"

**Concept.** *Ablaq* is masonry in alternating light and dark courses; its first clearly recorded use is in Damascus in 1109, and Mamluk façades in Aleppo add stones cut to lock into each other [V]. We take the stonework, not any building. **The shell is stone. The colour is the place.**

**Signature: المفصل المعشّق, the locking joint.** One curve, used five times: photo into row, header into motif panel, icon into button, photo into detail page, and finally **giver's stone into receiver's stone** when a meal changes hands. The app's one memorable moment is its actual purpose.
**Second device: مدماك الوقت.** Time left is a course of 8 stones that empties. Countable without colour, no ticking timer.

**Never changes:** stone surfaces, ink text, basalt primary button, status colours, type, icons, joint, layout, wording.
**Changes per governorate, only this:** `a`, `aDark`, `m`, `b`, motif tile, name, signature-food drawing. The header, selected tab, price, sakbeh tag, pins and joint accent read them. The accent follows the governorate being *browsed*; a listing elsewhere keeps its own name and tag colour.

**Shell tokens**

| Token | Light | Dark | Use |
|---|---|---|---|
| stone1 / stone2 | `#ECEEEB` / `#E1E5E2` | `#1A1F22` / `#21272A` | alternating rows |
| raised | `#F8F9F7` | `#2A3135` | fields, tab bar |
| ink / inkSoft | `#1D2528` / `#4C585C` | `#E3E7E4` / `#A9B4B5` | text |
| line / control | `#C5CCC9` / `#727E82` | `#3B4448` / `#7F8B8F` | dividers / outlines |
| basalt / onBasalt | `#253035` / `#F2F4F1` | `#BFC8C4` / `#1A1F22` | primary button |
| ok / urgent / danger | `#1E6644` / `#8F4300` / `#9E1F2C` | `#83CBA5` / `#F0B27A` / `#F3A5A5` | always with words |

No pure white page, no pure black.

**Governorates** (`a` deep fill and light-theme text, `aDark` dark-theme text, `m` quiet motif on `a`, `b` tag and course; ink text on `b`)

| Governorate | a | aDark | m | b | Motif | Food |
|---|---|---|---|---|---|---|
| دمشق Damascus | `#36489A` | `#A9B8F2` | `#5C70BA` | `#86CBBE` | Damask weave ogee | فتّة وتسقية |
| ريف دمشق Rif Dimashq | `#A03363` | `#F1A6C4` | `#B7547D` | `#F6B26B` | Apricot blossom, Al-Mrah rose [V] | مشمش وقمر الدين |
| حلب Aleppo | `#4F6724` | `#B9D184` | `#667E3A` | `#E0A3B4` | Stacked ghar soap [V, UNESCO 2024] | كباب بالكرز |
| حمص Homs | `#454C5C` | `#B9C1D2` | `#6C7485` | `#F2B99C` | Palmyra's colonnaded street [V] | حلاوة حمصية [V] |
| حماة Hama | `#693C70` | `#D9AEE0` | `#906397` | `#93CFC9` | Noria [V] | باطرش [V] |
| اللاذقية Latakia | `#0B5E8A` | `#8CC8EE` | `#397DA7` | `#F3C94B` | Ugaritic wedges | سمكة حرّة [V, one weak source] |
| طرطوس Tartus | `#0E6657` | `#80CDBB` | `#348373` | `#F29C86` | Arwad's wooden boats [V] | صيّادية [V] |
| إدلب Idlib | `#626014` | `#D3CE79` | `#7C792E` | `#8FCBD6` | Olive branch; `b` is Armanaz glass [V] | شعيبيات أريحا [V] |
| الرقة Raqqa | `#08676F` | `#79CDD3` | `#2E8189` | `#D3B8E0` | Raqqa ware jars, turquoise and purple [V] | سياييل [V] |
| دير الزور Deir ez-Zor | `#23693C` | `#8FCF9F` | `#428456` | `#F1DB86` | The suspension bridge (no longer standing [V]) | بامية ديرية [V] |
| الحسكة Hasakah | `#8C4A1B` | `#EDB48C` | `#A7673C` | `#EBCB74` | Wheat of the Jazira | كليجة [V] |
| درعا Daraa | `#A8351F` | `#F5AA98` | `#BE5842` | `#B4C2CA` | Bosra theatre tiers | مليحي [V] |
| السويداء As-Suwayda | `#5D3D8F` | `#C9B2EF` | `#8266B1` | `#E7CF87` | Straw trays [V] | لزّاقيات [V] |
| القنيطرة Quneitra | `#7D5600` | `#EDC36A` | `#976F20` | `#A8D08D` | Clover in honeycomb | عسل النفل [V] |

Not flagged [V] = common knowledge I did not source. Halawet el-jibn is left out on purpose: Hama and Homs both claim it [V]. **Two people from each governorate should approve its row before launch.**

**Contrast (computed, 192 pairs, 0 failures)**

| Group | Need | Worst |
|---|---|---|
| Shell text, light / dark | 4.5 | 5.43 / 6.22 |
| Control outlines | 3 | 3.29 |
| `a` on light surfaces | 4.5 | 5.01 (Aleppo) |
| `aDark` on dark surfaces | 4.5 | 6.81 (Damascus) |
| White on `a` / on `m` | 4.5 | 6.37 / 4.50 |
| Ink on `b` | 4.5 | 7.33 |
| `b` shape on `a` | 3 | 3.05 (Aleppo) |

Weak spot: Aleppo and Idlib greens are close (OKLab distance 0.031). Name, motif and `b` tell them apart; colour never works alone.

**Type.** **Changa** 600/700 for titles, numbers and buttons: squared, stone-cut, clear digits. **IBM Plex Sans Arabic** 400/600 for reading, Latin included. Both on npm as `@expo-google-fonts/*` and `@fontsource/*` [V]. App loads three files, 530 KB measured.
Sizes: governorate 36, screen title 25, row title 18, body 15, meta 13 (never smaller), price 22 / 38, tile digits 44, live number 122.
**Arabic display line-height is at least 1.5.** My first mock used 1.3 and it cut the dots off final ي; "بلدي" became "بلدى".
Digits: 0-9 by default, matching phone keypads; ٠١٢٣ in settings; input accepts both.

**Shapes.** Feed rows are full-width courses alternating stone1/stone2: **no cards, no shadows, no rounded corners, no gradients.** That is the look and also the speed: nothing to clip or blur. Controls: radius 4, height at least 46; handover targets at least 84. Icons: our own 24 px set, 2 px, square ends. No emoji.
**Assets.** Motifs become repeating PNG tiles at build time [A: about 2 KB each], not live SVG. Food drawings are the no-photo state and the brand.

**Motion.** Two animations only. Stones lock: 280 ms, once, with a haptic tick. Press: colour change, instant. No entrance animations, shimmer, pulsing or skeletons; cached rows appear immediately. Reduced motion removes the lock slide.

**Budgets (targets, not measured):** feed page of 20 at most 15 KB gzipped; thumbnail at most 9 KB WebP; first rows from cache within 1 s; handover screen opens with zero requests.

**Voice.** Spoken Syrian on buttons, plain standard Arabic for safety text. Phrases avoid gender where possible (من / إلى, not أعطت / أخدت). English is written, not translated: "A plate from a home in Bab Touma".

## 6. The mock, and what I fixed

`B_mock.png`: Aleppo, Latakia and Deir ez-Zor (night) side by side, detail, Damascus map, the four handover screens, all 14 governorates. The map is a hand-drawn sketch, not real tiles; the QR is decorative; business names are invented.
Criticism of version 1, then fixed: motifs at full strength shouted over the food (now tone on tone); header took 155 px (now 134); clipped ي dots; the joint cut into the name سامية; the night primary button was the brightest thing on screen (dimmed); mujaddara drawn for rice and peas; mixing `b` into `a` made mud on Latakia (now a same-hue tone); Raqqa and As-Suwayda were both circles (Raqqa became jars).
Still open: the feed is calm but uniform; real photos must be tried on it.

## 7. Notifications and language

**Local notifications first**, scheduled on the phone at acceptance: 30 min before, and at closing. They need no server, network or Google services. Server push (`expo-notifications`, development build) covers: claim accepted, cancelled, "فضيت", bad-food warning, message. Nearby offers: opt-in, two a day, quiet 22:00 to 08:00, except food warnings. Everything also lands in an in-app inbox, so a missed push loses nothing.

**Language is live, without restart.** Strings come from a store. The root view sets `direction: 'rtl' | 'ltr'`, which React Native 0.88 passes to its layout engine [V in source], and remounts by key. `I18nManager.forceRTL` is saved too, so the next cold start agrees. Code uses only start/end styles; a lint rule bans left/right. Admin web sets `dir` on `<html>`. Back arrows flip; digits, QR and keypad do not. [A] Native stack gestures may need that cold start to flip; I will test it first.

## 8. Risks, and Agent A

**Top 5 risks**
1. Two people collude on a fake handover. No method stops that; caps and the trace only expose the pattern.
2. A household's address leaks through chat or habit. Default to the landmark and remind the giver before release.
3. MapLibre performance on 2 GB phones is unmeasured. The sketch map is the safety net.
4. Regional pride: a wrong dish or motif offends. Hence local approval, and rows are data, not code.
5. `سكبة` is strongly tied to Ramadan in the press. Usage must stay year-round and neighbourly, with no seasonal religious styling.

**Three things I expect Agent A to get wrong**
1. Treating the handover as a token problem: 6 digits, one method, giver online. The elderly person, the dead phone and the son sent instead all fail.
2. Hiding the household pin but still returning exact distance or exact coordinates in the API response.
3. Offering tokens and "theming" as the design, so 14 governorates become 14 accent colours on the same rounded card.

**Sources:** [Sakbeh, SANA](https://sana.sy/culture-and-arts/2413144/) · [Erem](https://www.eremnews.com/entertainment/tt7xyxi) · [Enab Baladi](https://www.enabbaladi.net/636109) · [Ablaq](https://en.wikipedia.org/wiki/Ablaq) · [Joggling](https://en.wikipedia.org/wiki/Joggle_(architecture)) · [Aleppo façades, Heidelberg](https://books.ub.uni-heidelberg.de/arthistoricum/catalog/view/1008/1720/98171) · [Old notes end, Al Jazeera](https://www.aljazeera.net/ebusiness/2026/7/30/استبدال-الليرة-لماذا-عجلت-سوريا) · [Aleppo soap, UNESCO](https://ich.unesco.org/en/RL/craftsmanship-of-aleppo-ghar-soap-02132) · [Raqqa ware](https://en.wikipedia.com/wiki/Raqqa_ware) · [Siyayil, SANA](https://sana.sy/culture-and-arts/2368745/) · [Deiri okra, SANA](https://sana.sy/tourism/2237767/) · [Bridge](https://www.enabbaladi.net/481166/) · [Kleicha](https://www.enabbaladi.net/694640/) · [Mleihi](https://www.enabbaladi.net/710651/) · [Lazzaqiyat](https://www.enabbaladi.net/323218/) · [Straw craft](https://www.enabbaladi.net/315921/) · [Quneitra honey](https://www.enabbaladi.net/720747/) · [Ariha](https://www.enabbaladi.net/209399/) · [Armanaz glass](https://iwpr.net/8au1ey2v) · [Arwad boats](https://www.middleeasteye.net/features/we-are-people-sea-syrias-last-wooden-boat-builders) · [Batersh](https://tasteofbeirut.com/batersh-syrian-eggplant-and-meat-dish) · [Sayadieh](https://www.eremnews.com/entertainment/5eujxht) · [Halawet el-jibn dispute](https://www.eremnews.com/entertainment/fiv5u445dy) · [Homsi halawa](https://en.wikipedia.org/wiki/Syrian_cuisine) · [Palmyra colonnade](https://en.wikipedia.org/wiki/Great_Colonnade_at_Palmyra) · [Expo DOM components](https://docs.expo.dev/guides/dom-components/) · [MapLibre PMTiles](https://maplibre.org/maplibre-native/android/examples/data/PMTiles/). Read through search summaries, not full pages.
