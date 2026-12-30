# فرصة · Forsa

[بالعربي](#بالعربي) · [In English](#in-english)

---

<div dir="rtl">

## بالعربي

منصة سورية للأكل وبس:

- **بيع بتخفيض:** معمل أو مستودع أو محل أو مطعم عنده أكل رح يخرب، بيعرضه أرخص بـ 10% على الأقل.
- **سكبة:** أي حدا عنده أكل زيادة بيقدّمه بلا مقابل. كل حصة لشخص واحد بس.

كل تسليم إله سجل ما بينمحى: مين عطا، مين أخد، شو، إيمتى، وكيف تأكدنا. الخطة كاملة بـ [docs/PLAN.md](docs/PLAN.md).

### كيف بتشغّله

بدك [Docker](https://docs.docker.com/get-docker/) و [Node.js](https://nodejs.org) 22 أو أحدث. ما بدك ولا مفتاح ولا حساب بأي خدمة.

**1. السيرفر وقاعدة البيانات ولوحة الإدارة**

</div>

```bash
docker compose up --build --wait
docker compose exec api python -m app.db.demo
```

<div dir="rtl">

السطر التاني بيعبّي عروض وحسابات تجريبية بكل المحافظات الـ 14. العروض بتخلص بعد ساعات، شغّله مرة تانية ليرجع يعبّي.

**2. التطبيق بالمتصفح**

</div>

```bash
cd mobile
npm ci
npm run web
```

<div dir="rtl">

| شو | وين |
|---|---|
| التطبيق | http://localhost:8081 |
| لوحة الإدارة | http://localhost:5173 |
| واجهة البرمجة | http://localhost:8000/docs |

**الحسابات التجريبية** (كلمة السر `demo12345`)

| الرقم | مين |
|---|---|
| `0900000001` | ليلى، بتقدّم سكبة بدمشق |
| `0900000002` | سامية، حاجزة وحدة من سكبات ليلى |
| `0900000003` | عبد الرحمن، فرن بحلب |
| `0900000004` | يوسف، بيشتغل بنفس الفرن |
| `0900000005` | سامر، معمل بريف دمشق |
| `0900000000` | مدير اللوحة، كلمة السر `admin12345` |

لتجرّب التسليم: افتح التطبيق كسامية بمتصفح، وكليلى بمتصفح تاني (أو نافذة خاصة).

**على موبايلك:** الموبايل والكمبيوتر على نفس الشبكة، وحط رقم الكمبيوتر بالشبكة بدل `192.168.1.20`:

</div>

```bash
EXPO_PUBLIC_API_URL=http://192.168.1.20:8000/api/v1 npx expo start
```

<div dir="rtl">

### أشياء ممكن تحتاجها

| بدك | اكتب |
|---|---|
| توقفه | `docker compose down` |
| توقفه وتمحي كل البيانات | `docker compose down -v` |
| البورت مشغول عندك | `DB_PORT=5433 API_PORT=8001 ADMIN_PORT=5174 VITE_API_URL=http://localhost:8001/api/v1 docker compose up --build --wait` |
| والتطبيق على نفس البورت الجديد | `EXPO_PUBLIC_API_URL=http://localhost:8001/api/v1 npm run web` |
| تشوف شو عم يصير | `docker compose logs -f api worker` |
| تغيّر إعداد أو تضيف مفتاح | `cp .env.example .env` وعدّل بالملف. كل المفاتيح مشروحة جوّاته، المجاني والمدفوع |

كلمات السر هون معروفة للكل، يعني هالطريقة للتجربة بس. للإطلاق الحقيقي: [docs/OPERATIONS.md](docs/OPERATIONS.md).

</div>

---

## In English

A Syrian marketplace for food, and only food:

- **Discounted:** a factory, warehouse, shop or restaurant sells food that would spoil, at
  least 10 % cheaper.
- **Sakbeh:** anybody with food to spare gives it away. One portion, one person.

Every handover leaves a record that cannot be erased: who gave, who received, what, when,
and how we know.

### Run it

You need [Docker](https://docs.docker.com/get-docker/) and [Node.js](https://nodejs.org) 22
or newer. No key and no account with any service.

```bash
# 1. API, worker, database and admin web
docker compose up --build --wait
docker compose exec api python -m app.db.demo     # examples in all 14 governorates

# 2. the app, in a browser
cd mobile
npm ci
npm run web
```

| What | Where |
|---|---|
| App | http://localhost:8081 |
| Admin web | http://localhost:5173 |
| API | http://localhost:8000/docs |

**Accounts for trying** (password `demo12345`): `0900000001` Layla, who shares meals in
Damascus; `0900000002` Samia, who has claimed one; `0900000003` Abd al-Rahman, a bakery in
Aleppo; `0900000004` Yusuf, who works there; `0900000005` Samer, a factory near Damascus.
The administrator is `0900000000` with `admin12345`.

Example offers end after some hours; the demo command fills them up again. To see a
handover, open the app as Samia in one browser and as Layla in another.

On a phone in the same network, with your computer's address:

```bash
EXPO_PUBLIC_API_URL=http://192.168.1.20:8000/api/v1 npx expo start
```

| To | Type |
|---|---|
| stop | `docker compose down` |
| stop and forget all data | `docker compose down -v` |
| use other ports | `DB_PORT=5433 API_PORT=8001 ADMIN_PORT=5174 VITE_API_URL=http://localhost:8001/api/v1 docker compose up --build --wait` |
| and tell the app about them | `EXPO_PUBLIC_API_URL=http://localhost:8001/api/v1 npm run web` |
| see what happens | `docker compose logs -f api worker` |
| change a setting or add a key | `cp .env.example .env` and edit it; every key is explained there, free and paid |

These passwords are public, so this is for trying only. For real use see
[docs/OPERATIONS.md](docs/OPERATIONS.md).

### Work on it

The backend without Docker needs Python 3.12, and PostgreSQL 16 with PostGIS and
`btree_gist` (the `db` service above will do: `docker compose up -d db`).

```bash
cd backend
python3.12 -m venv .venv && . .venv/bin/activate
pip install --require-hashes -r requirements-dev.lock
alembic upgrade head
uvicorn app.main:app --reload          # and in a second window: python -m app.worker
```

The checks, which CI runs as well:

```bash
# backend/   needs PostgreSQL, and redis-server on the PATH (or TEST_REDIS_URL)
ruff check . && black --check . && mypy . && python -m tests.parallel

# mobile/ and admin-web/
npm run lint && npm run typecheck && npm test
```

`python -m tests.parallel` makes its own databases next to `TEST_DATABASE_URL`
(`localmarket_test` on this computer when it is not set) and empties them. The role needs
the right to create databases and extensions, as the one in the `db` service has.

### Where things are

[PROJECT_MAP.md](PROJECT_MAP.md) shows the code, and these explain it:

| Document | About |
|---|---|
| [PLAN.md](docs/PLAN.md) | what the product is and why (Arabic) |
| [CONTRACT.md](docs/CONTRACT.md) | every rule, number, field and error; binding for all parts |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md), [DATA_MODEL.md](docs/DATA_MODEL.md), [API.md](docs/API.md) | how it is built |
| [SECURITY.md](docs/SECURITY.md), [OPERATIONS.md](docs/OPERATIONS.md) | protecting and running it |
| [PERFORMANCE.md](docs/PERFORMANCE.md) | measured speed, and how to measure it again |
