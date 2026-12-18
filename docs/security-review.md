# Sign-in security review (day 10)

The security plan's sign-in, session and API-hardening sections compared with the code on
`main` after day 9, line by line. Plan:
<https://claude.ai/artifact/Gjs1ybxcwjKTr3aN2qWJa7>. Status: **done**, **partial**,
**fixed today** (changed on day 10), **later** (planned for a named day or phase) or
**gap** (needs a decision or a tracker day).

## Sign-up and verification

| Plan says | Status | Where, or what is missing |
|---|---|---|
| University domains on an allowlist kept in a table, not in code | done | `universities.email_domain`; exact match, no subdomains (`otp.university_for`) |
| 6-digit code, expires in 10 minutes, 5 tries | done | `app/services/otp.py`; tests in `test_otp.py` |
| Store only the code's hash | done | HMAC-SHA256 keyed with `AUTH_HMAC_KEY`, bound to the email |
| One account per university email | done | `users.email` is unique `citext`; `get_or_create_user` is safe under races |
| Keyed hash of banned emails to stop ban evasion | later | `banned_identities.email_hmac` exists; verify does not check it until moderation |
| Re-verify the university email once a year (graduates) | gap | no tracker day; needs `email_verified_at` checks and an alumni state |

## Login

| Plan says | Status | Where, or what is missing |
|---|---|---|
| Passkeys (WebAuthn) as the main login | gap | no tracker day yet; email code is the only login |
| Pilot fallback: email code plus a known-device check | partial | email code works; no known-device check |
| Lock after about 10 failures, with growing delays | partial | 5 tries per code plus 10 verifies an hour per email; no growing delay |
| CAPTCHA after 3 failures from one IP | gap | 60 verifies an hour per IP only |
| Passwords | n/a | none, by design |

## Sessions and tokens

| Plan says | Status | Where, or what is missing |
|---|---|---|
| Access tokens of 15 minutes | done | `app/core/tokens.py`, PyJWT HS256, fixed algorithm, issuer and audience |
| Rotating 30-day refresh tokens in a `sessions` table, revocable | done | `app/services/sessions.py`; one row per token, grouped by family |
| Refresh-token reuse revokes the whole family | done | tested end to end in `test_auth_tokens_api.py` |
| ... and alerts the user | partial | logged as a `refresh_token_reuse` warning; no email to the student yet |
| Mobile: tokens in Keychain / Keystore | later | day 11 (`expo-secure-store`) |
| Web: `HttpOnly`, `Secure`, `SameSite=Strict` cookies | n/a | no web client |
| Re-authenticate before dating, email change, export, delete | later | with those features (days 16 and 17 onwards) |
| Devices screen, "log out everywhere", email on a new device | gap | `sessions.device_label` is stored; no endpoint or screen yet |
| Logout and suspension take effect at once | done | every request checks the session family and account status |

## OWASP API Top 10 rows that touch sign-in

| Plan says | Status | Where, or what is missing |
|---|---|---|
| API1: queries filter by the current user, 404 not 403 | done for `/me` | no object endpoints yet; `get_owned_or_404()` comes with day 13 |
| API2: one vetted library for tokens, no custom crypto | done | PyJWT; HMAC from the standard library |
| API3: separate input and output models, `extra="forbid"` | done | every auth input forbids extra fields; `MeOut` lists its fields |
| API4: rate limits per user and IP in Redis | done for auth | fails closed (503) without Redis |
| API4: request timeouts | gap | none in the app; Render's proxy has its own limit |
| API8: docs off in production | fixed today | `/docs` **and** `/openapi.json` are now off in production (the schema was still served) |
| API8: strict CORS | done | no CORS middleware: browsers cannot call the API cross-origin |
| API8: security headers | fixed today | `Cache-Control: no-store` on every response (tokens must never be cached), `nosniff`, `X-Frame-Options`, `Referrer-Policy`; HSTS on staging and production |
| API8: generic error bodies | done | short codes (`invalid_code`, `not_authenticated`); FastAPI's plain 500 |
| API8: non-root containers | fixed today | `backend/Dockerfile` runs as user `kindred`; code is read-only to it |
| API9: no production data in staging | done | staging has its own database and secrets; see `docs/staging.md` |

## Logging, secrets and transport

| Plan says | Status | Where, or what is missing |
|---|---|---|
| Never log tokens or codes | done | tests read the log output for codes, tokens and emails |
| A filter that redacts sensitive keys as a safety net | fixed today | `redact_sensitive` in `app/core/logging.py` |
| Log IP prefix, never the full address | done | logs carry no IP; `sessions.ip_prefix` keeps /24 or /48 |
| Client IP behind the proxy from a trusted header | fixed today | `FORWARDED_HOPS`: the last `X-Forwarded-For` entry on Render; forged entries further left are ignored. Confirm on staging (`docs/staging.md`) |
| Request ID in logs | later | day 18 |
| Alerts on login-failure spikes and token reuse | gap | events are logged; no alerting until crash and error tracking (day 18) |
| Logs kept 12 months, searchable, not editable | gap | Render keeps logs only briefly; decide on a log store before the pilot |
| Separate secrets per environment | done | Render generates staging's `AUTH_HMAC_KEY` and `JWT_SECRET`; nobody copies them |
| Cloud secrets manager, rotate every 90 days | partial | Render's encrypted environment variables for staging; no rotation yet |
| TLS 1.2+ at the edge, HSTS | done on staging | Render serves HTTPS; the app sends HSTS |
| TLS from the API to Postgres | fixed today | `DATABASE_SSLMODE=require` on staging. Render's internal certificate is self-signed, so it encrypts but is not verified |
| TLS from the API to Redis | gap | Render Key Value is plain `redis://` on the private network. Accepted for staging (rate-limit counters, hashes only); revisit for production |
| App runs with a role that cannot DROP or ALTER; migrations use another role | gap | staging uses Render's single database owner for both. Needed before the pilot |

## Other findings

- **`main` requires the `backend` check but not `mobile`**: a pull request that breaks the
  app could merge. Add `mobile` as a required check in the branch protection settings.
- **The tracker shows almost nothing ticked**: its saved progress has one tick (day 19,
  task 4), so ticks seem to stay in one browser. Days 1 to 9 are done in the repo; day 1
  (store accounts) and day 5's install on the low-end phone cannot be checked from here.
- **Pilot readiness, not for staging**: passkeys, the known-device check, separate database
  roles, Redis TLS, log retention and alerting should each get a tracker day before real
  students sign up.
