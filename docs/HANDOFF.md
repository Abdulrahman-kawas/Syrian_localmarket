<div dir="rtl">

# تكملة المشروع مع ذكاء صناعي تاني

المشروع **مبني ومفحوص بمعظمه**، يعني الذكاء التاني بيكمّل عليه وما بيبلش من الصفر. إذا طلبت منه "ابنيلي التطبيق" رح يعمل نسخة أضعف. اعطيه المهام يلي تحت، وحدة وحدة.

## شو جاهز وشو لأ

| جاهز ومفحوص | لسا ما انبنى (مكتوب بالتفصيل بـ CONTRACT.md) |
|---|---|
| السيرفر وقاعدة البيانات: العروض، الحجز، الشات، البلاغات، لوحة الإدارة | القسم 14: التوثيق، الاسم المستعار، أسماء المنتجات، داتا السوق |
| التسليم بخمس طرق، ومين أخد من مين | القسم 15: السعر النازل لحاله، المعامل، العلف، منتجات المحل |
| تطبيق الموبايل بالعربي والإنكليزي، وفيه الخريطة | القسم 17: اللحوم والسمك والأكل المبرّد |
| لوحة الإدارة | القسم 16: الأدوية عن طريق الصيدليات |
| الموقع كامل (مجلد `website`): الصفحة الرئيسية بالمجسّمات، وصفحة العروض مع الدخول وخريطة الشوارع وتنزيل المحل، وبيانات تجريبية لكل المحافظات الـ 14 | شاشات هالأقسام بالتطبيق ولوحة الإدارة |

ملف `docs/DESIGN.md` المذكور بالخطة بينكتب بعد اختيار الديزاين. لحد وقتها، الديزاين موجود بـ `DESIGN_SYSTEM.md`.

## قبل أي شي: شغّله

اتبع [README.md](../README.md). إذا اشتغل عندك التطبيق ودخلت بحساب تجريبي، كل شي تمام وفيك تكمّل.

## كيف تشتغل مع الذكاء التاني

**إذا كان بيقرا مجلد كامل على الكمبيوتر** (أفضل بكتير): افتح مجلد المشروع فيه، والصق الأمر الأول، وبعده المهمة رقم 1.

**إذا كان شات عادي بالمتصفح:** لكل مهمة افتح محادثة جديدة، ارفع الملفات المكتوبة جنبها، والصق الأمر الأول ثم المهمة. انسخ الملفات يلي بيرجعها لمكانها.

بالحالتين:

1. **مهمة وحدة بالمرة**، بالترتيب.
2. بعد كل مهمة شغّل أمر الفحص. إذا طلع أحمر، انسخله الخطأ متل ما هو.
3. إذا نجح الفحص، احفظ نسخة: `git add -A && git commit -m "task 1"`. إذا خرّب شي بعدين، بترجع لهالنسخة.

## الأمر الأول (الصقه ببداية كل محادثة)

</div>

```text
You are continuing an existing, working project: a food app for Syria (Arabic first, English second).
Do NOT start over, do NOT change the stack, do NOT rewrite files you were not asked to change.

What it does: shops, factories, warehouses, farms and restaurants sell food at a discount before it goes
to waste. Anybody can give a free meal; one portion goes to exactly one person. Every handover leaves a
record that cannot be changed: who gave, who took, what, when, and how it was proven.

Stack: backend = Python, FastAPI, SQLAlchemy 2, PostgreSQL 16 with PostGIS, Alembic. App = Expo, React
Native, TypeScript. Admin = React, Vite.

Rules:
1. docs/CONTRACT.md decides everything: routes, shapes, limits, error codes. Read the section I name and
   sections 1 to 3 before you write code. If two rules contradict each other, stop and ask me.
2. PROJECT_MAP.md says where things are. Business rules live in backend/app/services, never in routes.
3. Never change an existing file in backend/alembic/versions. Add a new one.
4. Never weaken, skip or delete a test to make it pass. Every new rule gets a test.
5. Never invent statistics, reviews or shops. Demo data is marked as demo.
6. Homes are never shown exactly on the map. Phones, names of private people and who took from whom never
   appear in a public answer, a log or an export.
7. No payments in the app. No legal text: a law office writes it.
8. No keys or passwords in the code. A new setting goes into backend/app/core/config.py and .env.example.
9. Every text in the app and the admin exists in Arabic and English (files src/i18n/ar.ts and en.ts).
10. Must stay fast with millions of offers: no query without an index, no page without a limit.

Work in small steps. For every file you change, give me the whole file with its path. At the end tell me:
what you changed, which acceptance items are covered by which test, and what you did not do or could not check.
```

<div dir="rtl">

## المهام بالترتيب

لكل مهمة الصق هالأمر وبدّل الرقم:

</div>

```text
Do task 1 from docs/HANDOFF.md. First list the files you need to read and your steps in ten lines or fewer.
Then write the code and the tests. Then tell me the exact command to check it.
```

<div dir="rtl">

مع كل مهمة ارفع `docs/CONTRACT.md` و `PROJECT_MAP.md` والملفات يلي بالعمود الأخير (كلها جوا `backend/app/`).

### السيرفر

</div>

| Task | Build this section of CONTRACT.md | Passes when these acceptance items have tests | Attach from `backend/app/` |
|---|---|---|---|
| 1 | 14.1 and 14.2: trust line, alias | 29, 30, 31 | `models/accounts.py` `models/claims.py` `services/accounts.py` `services/cards.py` `services/providers.py` `services/claims.py` `schemas/accounts.py` `schemas/claims.py` |
| 2 | 14.3: verification of people and shops | 32, 33 | the files of task 1, `api/admin.py` `services/admin.py` `services/listings.py` `worker.py` `core/config.py` |
| 3 | 14.4: product names as typed, then a fixed list | 34 | `models/catalog.py` `services/listings.py` `services/feed.py` `core/arabic.py` `api/reference.py` `schemas/catalog.py` |
| 4 | 14.5 and 17.3: market data, stored from the first offer, exported without persons | 35 (57 only after task 5) | `worker.py` `services/lifecycle.py` `services/admin.py` `models/catalog.py` `reference.py` |
| 5 | 15.1 and 15.2: a lower price close to the expiry date, at cost | 37, 38, 39 | `services/listings.py` `services/claims.py` `services/lifecycle.py` `services/feed.py` `worker.py` `models/catalog.py` |
| 6 | 15.3, 17.1 and 17.2: what is refused, meat, fish, cold food | the table part of 40, and 54, 55, 56 | `reference.py` `services/listings.py` `schemas/catalog.py` `models/catalog.py` |
| 7 | 15.4: feed for animals | 40, 41 | `services/feed.py` `services/map.py` `services/listings.py` `schemas/catalog.py` |
| 8 | 15.5: whole lots for charities, farms and companies | 42, 43 | `services/claims.py` `services/reports.py` `services/trace.py` `schemas/claims.py` |
| 9 | 15.6 and 15.7: the shop's saved products, one product at every shop, what was saved | 45, 46 | `services/providers.py` `services/feed.py` `services/notices.py` `worker.py` `api/reference.py` |
| 10 | 16: medicines through pharmacies, switched off by default | 47 to 53 | `services/listings.py` `services/claims.py` `services/handover.py` `reference.py` `core/config.py` |

<div dir="rtl">

**فحص السيرفر** بعد كل مهمة (من مجلد `backend`، وقاعدة البيانات شغّالة):

</div>

```bash
pip install -r requirements-dev.lock     # أول مرة بس
ruff check . && mypy app && python -m tests.parallel
```

<div dir="rtl">

### التطبيق ولوحة الإدارة

بلّش فيهن بعد ما تخلص مهمة السيرفر المقابلة. ارفع كمان `DESIGN_SYSTEM.md` و `mobile/src/api/types.ts` و `mobile/src/api/endpoints.ts` و `mobile/src/i18n/ar.ts` و `en.ts`.

</div>

| Task | Screens | After task | Attach |
|---|---|---|---|
| 11 | Trust line, verified mark, alias, asking for verification; admin page for the requests | 2 | `mobile/src/app/listing/[id].tsx` `mobile/src/app/account.tsx` `mobile/src/app/provider/[id]/index.tsx` `admin-web/src/pages/Providers.tsx` |
| 12 | Product suggestions while typing; admin page for names and market data | 4 | `mobile/src/app/post.tsx` `mobile/src/lib/offerForm.ts` `admin-web/src/pages/Overview.tsx` |
| 13 | Price steps, at cost, then free; saved products, "شو ضل عندك اليوم؟" | 9 | `mobile/src/app/post.tsx` `mobile/src/app/(tabs)/give.tsx` `mobile/src/lib/offerForm.ts` |
| 14 | Factories: what is wrong with the batch, whole lots, feed on a screen of its own | 8 | `mobile/src/app/post.tsx` `mobile/src/app/search.tsx` `mobile/src/app/claim/[id]/index.tsx` |
| 15 | Meat, fish and cold food | 6 | `mobile/src/app/post.tsx` `mobile/src/lib/offerForm.ts` |
| 16 | Medicines, only when the server says it is on | 10 | `mobile/src/app/claim/[id]/finish.tsx` `mobile/src/app/search.tsx` |

<div dir="rtl">

**فحص التطبيق** (من مجلد `mobile`): `npm run typecheck && npm run lint && npm test`

**فحص لوحة الإدارة** (من مجلد `admin-web`): `npm run build && npm run lint && npm test`

## إذا الذكاء التاني اقترح هالأشياء، قلّه لأ

- "منعيد كتابة المشروع بتقنية تانية."
- "منشيل هالفحص لأنه عم يفشل."
- "منحط المفتاح بالكود مؤقتاً."
- "منخلي الحجز بلا قفل بقاعدة البيانات." بهالحالة شخصين بياخدو نفس الوجبة.
- أي ملف بيطلّع أسماء الناس أو أرقامها أو مين أخد من مين.

## قبل الإطلاق (ما بيعملها ذكاء صناعي)

مختص سلامة غذاء يراجع جدول المسموح وأيام اللحوم، وصيدلاني يراجع قائمة الأدوية، ومكتب المحاماة للنصوص، وشخصين من كل محافظة. القائمة كاملة بـ [PLAN.md](PLAN.md)، قسم "قراراتك أنت".

</div>
