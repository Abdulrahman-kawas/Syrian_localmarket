# Security

What is protected, how, and where to look. What is **not** covered is at the end.

## The five things worth protecting

| What | How |
|---|---|
| Where a home is | Everybody sees the middle of a 500 m cell and a rounded distance. The exact point and the address note are sent only to the receiver of an accepted claim, to the giver's own side and to administrators. `tests/test_geo.py` looks for the exact point in every answer a stranger can get |
| Who gave what to whom | Append-only, hash-linked record; the database refuses changes ([DATA_MODEL.md](DATA_MODEL.md)) |
| That food reaches the right person | Five kinds of proof with a stated strength (contract section 8). Codes belong to one claim, wrong tries are counted and closed, and the digits typed are never stored |
| Accounts | One account per proven address, short access tokens, refresh tokens that change on every use |
| What somebody receives | How much somebody took, and what of it was free, is shown to nobody but themselves. A giver learns only how often a person who asks failed to come. `tests/test_privacy.py` builds two worlds that differ in one thing, who took the food, and compares every answer of every route |
| Who is behind the market data | The stored facts hold no person, business or offer. The export leaves out every group in which fewer than five givers stand or one has more than half |
| Reports of illness | The offer stops at once, without waiting for an administrator |

## Accounts

- **An address opens the account that proved it, and no other.** Somebody who typed a
  stranger's address gets nothing, and loses it as soon as its owner comes.
- **Google:** signature against Google's published keys, RS256 only, `aud`, `iss`, `exp` and
  `email_verified` are required. Google speaks only for mailboxes it runs itself (Gmail, or
  a token with `hd`). For any other address a code is asked for once, because the mailbox
  may have changed hands since the Google account was made.
- **Codes:** 6 digits, 10 minutes. 5 codes a day and 5 wrong tries for an address from one
  network, 15 from all networks together. The digits are derived with a secret and never
  stored. `dev_code` is in the answer only in development and without a sender, and never
  for an administrator's address.
- **The button in the e-mail** carries the code behind the `#`, which no server on the way
  sees, and only to `SITE_URL`, never to an address that a request names. Outside the browser
  that asked, the page says whose account it is and waits for a press, so nobody is led into
  a stranger's account by a link.
- **Passwords** are for administrators unless `PASSWORD_SIGN_IN=all`: 8 characters or more, SHA-256 and then bcrypt (bcrypt alone would cut
  Arabic passwords after 36 letters). A login for an unknown account, or for somebody who
  is no administrator, takes as long as one with a wrong password and says the same.
- **Access token:** 30 minutes, HS256. The session behind it is checked on every request,
  so signing out, suspending and changing the password work at once.
- **Refresh token:** one use; 90 days. If an old one comes back later than a minute after
  its use, somebody copied it, and the session ends for both.
- **On the phone** tokens are in the system's key store. The browser version of the app is for
  development: it keeps them in local storage. **In the admin web** the access
  token is only in memory and the refresh token lasts as long as the tab.

## Who may do what

Visitors see teasers only: no price, no giver, no point, no quantity. The list of routes
that answer without a token is written down in `tests/test_visitors.py`; a new one fails
there until somebody adds it on purpose.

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
- **The live line** takes the access token in its first word, not in the address. Who may hear
  a conversation is checked for every conversation that is opened; a session that ends, a
  suspension and a block close the line or the conversation within seconds. Words, silence and new
  lines are limited (contract 28.1).
- SQL is always parameterised. Every field has a type and a length.
- An unexpected error answers `INTERNAL_ERROR` without details.

## Pictures

The type is read from the content, not from the name. More than 24 megapixels are refused
before decoding. The picture is drawn anew as WebP, so location, camera data and anything
hidden in the file are gone. Names cannot be guessed.

## The service outside that reads pictures and questions

Off until the operator sets a key. Then it gets one picture, drawn anew, or one sentence,
without e-mail addresses and long numbers, and nothing about who sent it. What comes back is
held against our own lists before it is used: it can fill a field that a person reads, or set
a filter, and nothing else. Pictures and questions are not kept and not written to the log.
People are told beside the field that a service outside reads it.

## Secrets

`python -m app.keys` makes `JWT_SECRET_KEY`, `PROOF_PEPPER` and `QR_SIGNING_KEY`. In
staging and production the server **refuses to start** when one is missing, too short, a
published example, or used twice; when `ALLOWED_HOSTS` or `CORS_ORIGINS` is open; when the
database password is a well-known one; when limits are off; or when neither Google nor a mail service
is set. It names the setting and never shows the value (`tests/test_config.py` starts the real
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
- Administrators have no second factor, and a code to an administrator's mailbox opens the
  same account as the password. Put the admin web behind a VPN or an access proxy, and
  protect that mailbox.
- Somebody with three or more networks can use up the 15 codes a day of an address. Its
  owner then gets in with Google or the next day; whoever is signed in stays so.
- Limits per address are shared by everybody behind the same mobile carrier address. See
  "Before going live" in [OPERATIONS.md](OPERATIONS.md).
- No outside party has tested this system.
