# Security

What is protected, how, and where to look. What is **not** covered is at the end.

## The five things worth protecting

| What | How |
|---|---|
| Where a home is | Everybody sees the middle of a 500 m cell and a rounded distance. The exact point and the address note are sent only to the receiver of an accepted claim, to the giver's own side and to administrators. `tests/test_geo.py` looks for the exact point in every answer a stranger can get |
| Who gave what to whom | Append-only, hash-linked record; the database refuses changes ([DATA_MODEL.md](DATA_MODEL.md)) |
| That food reaches the right person | Five kinds of proof with a stated strength (contract section 8). Codes belong to one claim, wrong tries are counted and closed, and the digits typed are never stored |
| Accounts | Verified phone or e-mail, bcrypt, short access tokens, refresh tokens that change on every use |
| Reports of illness | The offer stops at once, without waiting for an administrator |

## Accounts

- **Passwords:** 8 characters or more, SHA-256 and then bcrypt (bcrypt alone would cut
  Arabic passwords after 36 letters). A login for an unknown account takes as long as one
  with a wrong password.
- **Codes:** 6 digits, 10 minutes, 5 tries, 5 codes a day. The digits are derived with a
  secret and never stored. `dev_code` appears only when no sender is configured, and
  production refuses to start like that.
- **Access token:** 30 minutes, HS256. The session behind it is checked on every request,
  so signing out, suspending and changing the password work at once.
- **Refresh token:** one use; 90 days. If an old one comes back later than a minute after
  its use, somebody copied it, and the session ends for both.
- **On the phone** tokens are in the system's key store. The browser version of the app is for
  development: it keeps them in local storage. **In the admin web** the access
  token is only in memory and the refresh token lasts as long as the tab.

## Who may do what

Every service function checks the caller itself: membership for a business, one of the two
sides for a claim or conversation, `role = admin` for `/admin`. What a stranger may not
know about answers `NOT_FOUND`. In the admin web, reading a trace or a person writes an
`audit` row, and so does every action. Administrators have no way to read conversations.

## Requests

- Limits per account, address and claim (contract section 12), counted in PostgreSQL or
  Redis under keyed hashes. If the store fails, each process counts by itself; a limit is
  never skipped.
- `X-Forwarded-For` is trusted for exactly as many steps as `TRUSTED_PROXY_HOPS` says.
- Bodies are cut off at 256 KB (pictures: 10 MB) while they arrive. Unknown host names are
  refused, web origins are listed.
- SQL is always parameterised. Every field has a type and a length.
- An unexpected error answers `INTERNAL_ERROR` without details.

## Pictures

The type is read from the content, not from the name. More than 24 megapixels are refused
before decoding. The picture is drawn anew as WebP, so location, camera data and anything
hidden in the file are gone. Names cannot be guessed.

## Secrets

`python -m app.keys` makes `JWT_SECRET_KEY`, `PROOF_PEPPER` and `QR_SIGNING_KEY`. In
staging and production the server **refuses to start** when one is missing, too short, a
published example, or used twice; when `ALLOWED_HOSTS` or `CORS_ORIGINS` is open; when the
database password is a well-known one; when limits are off; or when no way to send codes is
set. It names the setting and never shows the value (`tests/test_config.py` starts the real
processes).

No client contains a secret. The public key for QR codes comes with `GET /config`.
`.env`, `.env.local-keys` and media are ignored by git.

Changing a secret:

| Secret | Effect |
|---|---|
| `JWT_SECRET_KEY` | everybody signs in again |
| `PROOF_PEPPER` | codes of open claims change; people see the new ones on their next refresh, codes on paper are void |
| `QR_SIGNING_KEY` | raise `QR_SIGNING_KID` at the same time; QR codes on screens renew themselves |

## Logs

JSON lines without passwords, tokens, codes, phone numbers or e-mail addresses; what
PostgreSQL quotes from a row is cut out (`tests/test_app.py`). There is no access log,
because its lines would contain people's coordinates.

## Not covered

- Nobody can prove **who stood at the door**, only which accounts and which phone took
  part. A code on paper can be used by whoever holds it; it is marked `by_delegate`.
- Somebody with full rights on the database can remove the triggers and rebuild a chain.
- The apps do not pin certificates; they rely on the system's TLS checks. (The first
  version claimed pinning; the plugin for it does not exist any more.)
- Uploaded pictures are not scanned for content. Reports and `hide` are the tools.
- Administrators sign in with a password only; there is no second factor. Put the admin web
  behind a VPN or an access proxy.
- Limits per address are shared by everybody behind the same mobile carrier address. See
  "Before going live" in [OPERATIONS.md](OPERATIONS.md).
- No outside party has tested this system.
