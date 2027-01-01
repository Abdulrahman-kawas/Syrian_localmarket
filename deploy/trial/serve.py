"""One address for a trial with a few friends: website, app, admin pages and server in one process.

    /            the website (website/)          /app/      the app, web build (mobile/)
    /admin/      the admin pages (admin-web/)    /api/v1    the server (backend/)

Nobody gets in without the word in TRIAL_CODE: share the link  https://<address>/?k=<word>  once, and the
browser remembers it. Everything runs with example data and shows sign-in codes on the page instead of
sending e-mail, so this is for a trial only. Real operation is described in infra/.

Settings: DATABASE_URL (PostgreSQL 16 with PostGIS), TRIAL_CODE (6 or more characters), TRIAL_SECRET (32 or
more random characters; the server's keys are made from it), PORT, SITE_ROOT.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import logging
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode

log = logging.getLogger("trial")
CODE = os.environ.get("TRIAL_CODE", "").strip()
SECRET = os.environ.get("TRIAL_SECRET", "").strip()
SITE = Path(os.environ.get("SITE_ROOT", "/srv/site")).resolve()
HOURS_BETWEEN_SAMPLES = 3
COOKIE, REMEMBER = "trial", 40 * 24 * 3600
SERVER_PATHS = ("/api/", "/media/", "/health")


def key(name: str) -> str:
    return hmac.new(SECRET.encode(), name.encode(), hashlib.sha256).hexdigest()


def prepare() -> None:
    """What the server needs to know, before it is imported."""
    if len(SECRET) < 32:
        sys.exit("TRIAL_SECRET is missing or shorter than 32 characters")
    if len(CODE) < 6:
        sys.exit("TRIAL_CODE is missing or shorter than 6 characters: choose the word your friends will use")
    settings = {
        "APP_ENV": "development",  # shows sign-in codes on the page: there is no e-mail sender in a trial
        "JWT_SECRET_KEY": key("jwt"),
        "PROOF_PEPPER": key("pepper"),
        "QR_SIGNING_KEY": key("qr"),
        "SEED_ADMIN_PASSWORD": key("admin")[:20],
        "PASSWORD_SIGN_IN": "admins",
        "STORAGE_PROVIDER": "database",  # the disk of a free host is wiped at every restart
        "TRUSTED_PROXY_HOPS": "1",
        "DB_POOL_SIZE": "5",
        "DB_MAX_OVERFLOW": "5",
        "IMAGE_WORKERS": "1",
    }
    for name, value in settings.items():
        os.environ.setdefault(name, value)


prepare()

# --- the door ------------------------------------------------------------------------------------------------
PASS = key(f"door:{CODE}")
wrong: dict[str, list[float]] = {}  # address -> times of wrong words in the last ten minutes
DOOR = """<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta name="robots" content="noindex"><title>لمّة</title><style>body{{margin:0;min-height:100vh;display:grid;place-items:center;
background:#0A2620;color:#EEF5F0;font:18px/1.6 system-ui,sans-serif}}form{{width:min(340px,86vw);text-align:center}}h1{{font-size:44px;margin:0}}
input,button{{box-sizing:border-box;width:100%;min-height:54px;margin-top:12px;border:0;border-radius:14px;font:inherit;text-align:center}}
button{{background:#A6DDBB;color:#0A2620;font-weight:700}}</style><form method="post" action="/enter"><h1>لمّة</h1><p>{say}</p>
<input name="k" type="password" autocomplete="off" required aria-label="كلمة التجربة / trial word"><input type="hidden" name="to" value="{to}">
<button>فوت · Enter</button></form></html>"""


def header(scope, name: bytes) -> str:
    return next((v.decode("latin-1") for k, v in scope["headers"] if k == name), "")


def visitor(scope) -> str:
    seen = [part.strip() for part in header(scope, b"x-forwarded-for").split(",") if part.strip()]
    return seen[-1] if seen else (scope.get("client") or ("?",))[0]


def may_try(who: str) -> bool:
    since = time.time() - 600
    for address in [a for a, times in wrong.items() if times[-1] < since]:
        del wrong[address]
    return len([t for t in wrong.get(who, []) if t > since]) < 8 and len(wrong) < 500


def inside(scope) -> bool:
    cookies = (part.strip().partition("=") for part in header(scope, b"cookie").split(";"))
    return any(name == COOKIE and hmac.compare_digest(value.encode("latin-1"), PASS.encode()) for name, _, value in cookies)


async def answer(send, status: int, body: bytes = b"", *headers: tuple[bytes, bytes]) -> None:
    await send({"type": "http.response.start", "status": status, "headers": [(b"content-length", str(len(body)).encode()), (b"x-robots-tag", b"noindex, nofollow"), (b"referrer-policy", b"no-referrer"), *headers]})
    await send({"type": "http.response.body", "body": body})


def local(to: str) -> str:
    """Only a path on this address, never another site."""
    return to if to.startswith("/") and not to.startswith("//") and "\\" not in to and to.isprintable() else "/"


async def door(scope, receive, send) -> None:
    path, query = scope["path"], parse_qs(scope["query_string"].decode("latin-1"), keep_blank_values=True)
    word, to = None, path
    if scope["method"] == "POST" and path == "/enter":
        body = b""
        while len(body) < 4096:
            part = await receive()
            body += part.get("body", b"")
            if not part.get("more_body"):
                break
        form = parse_qs(body[:4096].decode("utf-8", "replace"))
        word, to = form.get("k", [""])[0], form.get("to", ["/"])[0]
    elif "k" in query:
        word = query.pop("k")[0]
        to = path + (f"?{urlencode(query, doseq=True)}" if query else "")
    who, say = visitor(scope), "تجربة بين رفقات. اكتب كلمة التجربة.<br>A trial among friends. Type the word."
    if word is not None:
        if not may_try(who):
            return await answer(send, 429, DOOR.format(say="محاولات كتير. جرّب بعد 10 دقايق.<br>Too many tries. Wait ten minutes.", to="/").encode(), (b"content-type", b"text/html; charset=utf-8"))
        if hmac.compare_digest(word.strip().encode(), CODE.encode()):
            secure = "; Secure" if header(scope, b"x-forwarded-proto") == "https" or scope.get("scheme") == "https" else ""
            return await answer(send, 303, b"", (b"location", local(to).encode("ascii", "ignore")), (b"set-cookie", f"{COOKIE}={PASS}; Path=/; Max-Age={REMEMBER}; HttpOnly; SameSite=Lax{secure}".encode()), (b"cache-control", b"no-store"))
        wrong.setdefault(who, []).append(time.time())
        say = "مو هاي الكلمة.<br>That is not the word."
    if path.startswith("/api/"):
        return await answer(send, 401, b'{"error":{"code":"TRIAL_CLOSED","message":"Open the trial link first","details":{}}}', (b"content-type", b"application/json"))
    await answer(send, 401, DOOR.format(say=say, to=html.escape(local(to), quote=True)).encode(), (b"content-type", b"text/html; charset=utf-8"), (b"cache-control", b"no-store"))


# --- files ---------------------------------------------------------------------------------------------------
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("video/mp4", ".mp4")
FOR_EVER = ("/app/_expo/static/", "/app/assets/", "/admin/assets/", "/fonts/", "/vendor/")


def find_files() -> dict[str, Path]:
    return {f"/{p.relative_to(SITE).as_posix()}": p for p in SITE.rglob("*") if p.is_file() and p.suffix != ".gz"}


FILES = find_files()


async def file(scope, send) -> None:
    path = scope["path"]
    if path in ("/app", "/admin"):
        return await answer(send, 308, b"", (b"location", f"{path}/".encode()))
    if path.endswith("/"):
        path += "index.html"
    found = FILES.get(path)
    if found is None and "." not in path.rsplit("/", 1)[-1]:  # a page inside the app
        path = next((f"/{part}/index.html" for part in ("app", "admin") if path.startswith(f"/{part}/")), path)
        found = FILES.get(path)
    if found is None:
        return await answer(send, 404, b"Not found", (b"content-type", b"text/plain"))
    kind = mimetypes.guess_type(found.name)[0] or "application/octet-stream"
    packed = found.with_name(found.name + ".gz")
    use = packed if "gzip" in header(scope, b"accept-encoding") and packed.is_file() else found
    stat = use.stat()
    tag = f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"'
    headers = [
        (b"content-type", (f"{kind}; charset=utf-8" if kind.startswith("text/") or kind.endswith("json") else kind).encode()),
        (b"etag", tag.encode()),
        (b"cache-control", b"public, max-age=31536000, immutable" if path.startswith(FOR_EVER) else b"no-cache"),
        (b"vary", b"accept-encoding"),
        (b"x-content-type-options", b"nosniff"),
        *([(b"content-encoding", b"gzip")] if use is packed else []),
    ]
    if header(scope, b"if-none-match") == tag:
        return await answer(send, 304, b"", *headers)
    headers.append((b"accept-ranges", b"bytes"))
    part = re.fullmatch(r"bytes=(\d+)-(\d*)", header(scope, b"range"))  # Safari plays a film only when it can ask for pieces of it
    if part and use is found and scope["method"] == "GET" and header(scope, b"if-range") in ("", tag):
        first, last = int(part[1]), min(int(part[2] or stat.st_size), stat.st_size - 1)
        if first >= stat.st_size:
            return await answer(send, 416, b"", (b"content-range", f"bytes */{stat.st_size}".encode()))
        if first <= last:
            with use.open("rb") as film:
                film.seek(first)
                return await answer(send, 206, film.read(last - first + 1), *headers, (b"content-range", f"bytes {first}-{last}/{stat.st_size}".encode()))
    await answer(send, 200, b"" if scope["method"] == "HEAD" else use.read_bytes(), *headers)


# --- together ------------------------------------------------------------------------------------------------
from app.main import app as server  # noqa: E402  (needs the settings above)


async def app(scope, receive, send) -> None:
    if scope["type"] != "http":
        return await server(scope, receive, send)
    path = scope["path"]
    if path == "/robots.txt":
        return await answer(send, 200, b"User-agent: *\nDisallow: /\n", (b"content-type", b"text/plain"))
    if path.startswith("/health"):
        return await server(scope, receive, send)
    if path == "/enter" or not inside(scope) or b"k=" in scope["query_string"][:2]:
        return await door(scope, receive, send)
    if path.startswith(SERVER_PATHS):
        return await server(scope, receive, send)
    if scope["method"] not in ("GET", "HEAD"):
        return await answer(send, 405)
    await file(scope, send)


def samples() -> None:
    """Keeps example offers alive: some end every hour."""
    from app.db.demo import fill
    from app.db.session import SessionLocal

    while True:
        try:
            with SessionLocal() as db:
                log.warning("example data: %s live offers", sum(fill(db, SITE)["live"].values()))
        except Exception:  # the trial goes on with what is there
            log.exception("example data could not be made")
        time.sleep(HOURS_BETWEEN_SAMPLES * 3600)


def background() -> None:
    from app.worker import Worker

    while True:
        try:
            Worker().run()
        except Exception:
            log.exception("the background work stopped and starts again")
        time.sleep(5)


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.WARNING)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    threading.Thread(target=background, daemon=True).start()
    if os.environ.get("TRIAL_SAMPLES", "yes") != "no":
        threading.Thread(target=samples, daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
