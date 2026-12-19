# Decision log

One entry per decision, newest at the bottom. Say what was chosen, why, and what was
rejected. Mark drafts until Erlich confirms them.

## 2026-12-08: Monorepo with `backend/`, `mobile/`, `docs/`

- **Chosen**: one repository, three top-level folders.
- **Why**: one developer, one place for plans, code and CI.

## 2026-12-07: Stack (draft)

- **Chosen**: FastAPI + Postgres 16 with pgvector; React Native + Expo with EAS builds.
- **Rejected for now**: Flutter (kept as the alternative in the build plan); a separate
  vector database (pgvector in the same Postgres is enough for the pilot).

## 2026-12-07: Personality model (draft)

- **Chosen**: Big Five via Mini-IPIP, scored in code, five `smallint` columns.
- **Rejected**: MBTI pairings (weak evidence).

## 2026-12-07: Privacy baseline (draft)

- Dating data in a separate encrypted `dating_profiles` table.
- No GPS, phone number or NID.
- LLM receives masked, single-user data only.
- Pilot limited to students aged 18+.

## 2026-12-08: Local Postgres in Docker Compose (draft)

- **Chosen**: `pgvector/pgvector:pg16` image, compose file and `.env.example` in
  `backend/`, port bound to `127.0.0.1`, extension created by an init script.
- **Why**: the official pgvector image matches Postgres 16 without a custom Dockerfile;
  keeping the files in `backend/` puts them next to the code that reads the settings.
- **Note**: Alembic should still run `CREATE EXTENSION IF NOT EXISTS vector` (day 6), since
  managed staging Postgres will not run the init script.

## 2026-12-08: Backend skeleton (draft)

- **Chosen**: uv with a committed `uv.lock`; pydantic-settings for configuration;
  structlog for logging (readable locally, JSON lines on staging and production, uvicorn
  logs in the same format); mypy in strict mode; ruff with the security (`S`) rules.
- **`GET /health`** is a liveness check only and does not query the database, so a
  database outage does not make the platform restart a healthy process. A separate
  readiness check can be added with staging (day 10) if needed.
- **`DATABASE_URL`** is a secret value in settings, so the password never appears in logs or
  error output. A test checks this.
- **Pre-commit** lives at the repo root and runs ruff and mypy from `backend/` through uv,
  plus a hook that refuses any `.env` file.
- **Test client**: `httpx2`, because Starlette deprecated `httpx` for its test client.

## 2026-12-08: Continuous integration (draft)

- **Chosen**: one GitHub Actions job, `backend`, on every pull request and push to `main`:
  `uv sync --locked`, every pre-commit hook, ruff, ruff format, strict mypy, a Postgres 16 +
  pgvector service check, and pytest. Actions pinned to commit SHAs; the workflow can only
  read the repo.
- **No path filters**: the job runs on every PR, so as the required check it never sits
  "pending" on a docs-only change.
- **`main` protection**: pull request required, `backend` check required, no required
  approvals (one developer cannot approve their own PR).

## Open

- Store accounts in a personal name or a company (Google personal accounts need 12 testers
  for 14 days; a company needs a D-U-N-S number).
- Android application ID: `com.erlichbachman.kindred` is used for the development build
  (2026-12-13). Confirm it, and choose the iOS bundle identifier, before the first store
  build (day 15); neither can change once the store listing exists.

## 2026-12-12: First mobile screens (draft)

- **Chosen**: Expo SDK 58 from `create-expo-app` (default template, demo files removed),
  expo-router with `src/app/`. Classic `Tabs` (five tabs) and a root `Stack` that uses
  `Stack.Protected` to show login when signed out. Icons from `@expo/vector-icons`.
  Light theme only, colours from the clickable demo in `src/theme.ts`.
- **Mock only**: login accepts any 6-digit code, data lives in `src/data/mock.ts`, and the
  session is in memory. Nothing is stored on the phone, so no AsyncStorage question yet.
- **Checks**: ESLint (`eslint-config-expo`), `tsc`, and Node's built-in test runner for
  plain TypeScript helpers (no Jest yet). CI gets a `mobile` job; it is not a required check.
- **Differs from the tracker**: the tracker puts "Hello Kindred" on day 5 and real screens
  later. This slice jumps ahead with mock screens so they can be tried in Expo Go; backend
  wiring still follows the tracker.
- **Not yet**: `eas init` (Erlich runs it locally), swipe gestures on Discover, onboarding
  chat with Kin, groups, chat and profile screens.

## 2026-12-12: Mobile checks and development build (draft)

- **Carried over** from the earlier day 5 skeleton (never merged) onto PR 5's screens.
- **Strictness**: ESLint adds Prettier (single quotes, 100 columns, like the backend's
  ruff) with zero warnings allowed, and blocks `console.log`, `==` and AsyncStorage imports.
  TypeScript adds `noUncheckedIndexedAccess`, `noImplicitOverride` and
  `noFallthroughCasesInSwitch`; PR 5's code already passed them. Prettier reformatted 12
  files; a minified Android bundle built before and after is byte-identical.
- **CI**: the `mobile` job runs `npm run lint` and `npm run format:check` in place of
  `npx expo lint`. It is still not a required check.
- **Development build**: `expo-dev-client` added; `eas.json` has `development` and
  `preview` profiles that build APKs for direct install. `npx expo start` now targets the
  development build; `npx expo start --go` still opens Expo Go.
- **Folder**: the app lives in `mobile/`, as in CLAUDE.md. The tracker's day 1 task says
  `app/`; with expo-router, screens live in `mobile/src/app/`. The tracker was not changed.
- **Kept from PR 5**: its icon, `app.json` colours and light theme, `AGENTS.md`.
- **EAS project**: `@erlichbachman/kindred`, owned by the personal Expo account (not
  `erlichbachmans-team`), matching store accounts in a personal name for the pilot.
  Builds, signing credentials and the project ID belong to that account.

## 2026-12-13: First models and migration (draft)

- **Tables**: `universities`, `users`, `profiles`, `consents`, from the schema plan with the
  security plan's changes applied where they are about these tables.
- **18+ confirmation**: `consents.confirmed_18_plus`, required by a check constraint on the
  `core` consent, as CLAUDE.md says. Erlich chose this over the security plan's
  `users.birth_year` and `users.is_adult`; no birth year is stored. The security plan
  still lists those columns and should be updated.
- **`consents`**: purposes `core`, `llm_onboarding`, `dating`, `analytics`. A grant is a new
  row and withdrawal sets `withdrawn_at`, so history is kept; one active grant per user and
  purpose. Rows are deleted with the user (cascade). Open: whether the PDPA rules, once
  issued, require keeping proof of consent after account deletion.
- **`profiles`**: Big Five columns nullable (skipped is NULL, per CLAUDE.md; the schema
  sketch had them required), each limited to 4 to 20. `photo_key` and `photo_blur_key`
  replace `photo_url` (security plan: private storage keys, never public URLs).
- **`users`**: email is `citext`, unique regardless of case. `deleted_at` added (security
  plan). The plan's lookup hash for email is left for later.
- **Pilot university**: AIUB, `student.aiub.edu`, Dhaka, inserted by `app/seed.py`. The
  domain match is exact; other AIUB domains are not allowed unless added.
- **Migration** creates the `citext` and `vector` extensions and drops them, and the enum
  types, on downgrade. CI runs `alembic upgrade head`, `alembic check` and the seed on an
  empty database, and the tests downgrade to empty and upgrade again.

## 2026-12-13: Rest of the schema (draft)

- **Scope (Erlich)**: 30 new tables in one migration: the schema plan's remaining
  profile, matching, chat, groups and moderation tables, plus the security plan's
  `dating_profiles`, `user_keys`, `report_evidence`, `moderator_scopes`,
  `banned_identities` and `data_requests`. 34 tables in all.
- **Not yet (Erlich)**: `profile_embeddings` waits until embeddings are built (day 31+),
  when the model, and so the vector size, is known; the schema plan's `vector(768)` was a
  placeholder. Auth tables (`email_verifications`, `sessions`, `webauthn_credentials`)
  come with the auth code on days 8 and 9.
- **`feedback_events` (Erlich)**: a plain table with an index on `created_at`, not
  partitioned by month as both plans say. Alembic's autogenerate and `alembic check` do
  not handle partitions. 90-day retention will be a delete job; partition later in a new
  migration if volume needs it.
- **Account deletion (Erlich)**: the user's own data cascades (modes, tags, schedule,
  onboarding, dating profile, keys, blocks, memberships, direct chats and their messages).
  Safety and compliance records (`reports`, `report_evidence`, `moderation_actions`,
  `audit_log`, `data_requests`) are kept, with every link to the account set to NULL, so
  deleting an account cannot erase reports against it.
- **Dating data**: only in `dating_profiles`, as `prefs_ciphertext` plus a keyed-hash
  `match_bucket` for filtering. A check constraint stops `user_modes` from holding any
  dating preferences, and groups cannot use dating mode.
- **Ciphertext columns**: `messages.body_ciphertext`, `dating_profiles.prefs_ciphertext`
  and `report_evidence.snapshot_ciphertext`, each with `key_version`. No encryption code
  yet; it comes with the features that write these tables.
- **Smaller choices, to confirm**:
  - `user_keys` is keyed by `(user_id, version)`, not `user_id` alone as in the security
    plan, so a data key can be rotated; `key_version` elsewhere points at it.
  - `report_evidence` should be encrypted with a service key, not the user's key, so
    crypto-shredding a user does not destroy evidence during the 2-year retention.
  - Kin's messages (no sender): which key encrypts them is open.
  - A sender's messages in group chats are deleted with their account.
  - `enrollments` has `term` in its primary key, so a retake is a new row.
  - `reports` gains `closed_at` (start of the 2-year retention clock). The security plan's
    `reporter_visible` is left out until its meaning is settled.
  - `daily_answers.visibility` has only `connections` for the pilot (security plan).
  - `schedule_slots.weekday` uses 0 = Monday, as in Python's `date.weekday()`.
- **Indexes**: every foreign key has an index whose leading columns are the key (a
  primary key or unique constraint counts); a test checks this in the catalog.
- **Enums**: the migration creates each new enum type once (`match_mode` is shared by
  five tables, `user_role` exists since day 6) and drops them on downgrade.
- **Not yet**: Postgres row-level security and the separate database roles from the
  security plan. The tracker has no day for them yet; staging (day 10) is the natural
  place. `role_permissions` has no rows yet.
- **Plan updates needed**: the schema plan (dating data, `photo_key`, `body_ciphertext`,
  partitioning, embeddings) and the security plan (`user_keys` key, evidence key,
  `closed_at`) should be updated to match.

## 2026-12-17: Email one-time codes (draft)

- **Rate limits in Redis (Erlich)**, as the security plan says: Redis 7.4 in
  `docker-compose.yml` and as a CI service. Fixed windows: one code a minute and 5 an
  hour per email, 60 an hour per IP. The IP limit is generous because many students share
  one campus Wi-Fi address; tune it in the pilot. Redis keys hold only keyed hashes of the
  email or IP and expire with their window. If Redis is down, the endpoint answers 503
  (fails closed). Tests use fakeredis, plus one test against the real CI server.
- **Hashing**: codes and emails are stored as HMAC-SHA256 keyed with a new secret,
  `AUTH_HMAC_KEY` (at least 32 characters), not a plain hash: a 6-digit code has only a
  million values, so a plain hash in a stolen database could be reversed in seconds. The
  code hash is bound to the email, so a code only works for its own address. The email
  hash is the same function planned for `banned_identities.email_hmac`.
- **`email_verifications`**: as in the security plan (`email_hash`, `code_hash`,
  `attempts`, `expires_at`, `consumed_at`) plus `created_at`; not linked to `users`,
  because the code is asked for before the account exists. A new code marks older
  unused ones as consumed.
- **Allowlist**: the part after `@` must equal a university's `email_domain` exactly
  (no subdomains). Non-university emails get 422 `not_university_email`; the domain list
  is not secret, and the answer says nothing about whether an account exists.
- **Verification**: `check_code` (service only) covers wrong, expired, reused and
  locked codes, with a row lock so two parallel tries cannot both succeed. The endpoint
  that uses it, and the tokens, are day 9.
- **Email**: plain SMTP through a small `EmailSender` interface. Locally Mailpit
  (v1.21) catches everything. The code is in the body only, not the subject, so it does
  not show in lock-screen previews. Staging and production need a real provider with TLS
  (day 10).
- **Not yet**: the IP comes from the socket; behind the staging proxy it must come from a
  trusted forwarded header (day 10). Old `email_verifications` rows are not cleaned up
  yet. Banned emails are not checked yet (`banned_identities` is empty until moderation
  exists). Codes typed in Bengali digits are refused; the app should use a numeric
  keypad.

## 2026-12-18: Sessions and tokens (draft)

- **Access tokens (Erlich)**: JWTs from PyJWT, HS256, signed with a new secret
  `JWT_SECRET` (kept apart from `AUTH_HMAC_KEY` so either can be rotated alone). They last
  15 minutes and carry the user (`sub`) and the sign-in (`sid`, the session family). The
  algorithm, issuer and audience are fixed when reading. Every request also checks that
  the family still has a live refresh token and the user is active: one indexed lookup,
  and logout or suspension takes effect at once instead of after 15 minutes.
- **`sessions`**: as in the security plan (`refresh_hash`, `family_id`, `device_label`,
  `ip_prefix`, `last_used_at`, `revoked_at`) plus `expires_at`. One row per refresh
  token; a refresh revokes the row and adds the next one in the same family. Refresh
  tokens are 256-bit random strings stored as HMAC-SHA256 hashes. Expiry is 30 days from
  the last refresh, so an app used weekly stays signed in.
- **Reuse detection**: a revoked refresh token that comes back revokes its whole family
  and logs a `refresh_token_reuse` warning. There is no grace period, so an app that
  retries a refresh after a dropped connection signs the student out; the app must send
  one refresh at a time. Revisit if the pilot shows this happening.
- **Accounts**: created on the first successful verify (one per university email, safe
  against two parallel first sign-ins). Suspended or deleted accounts get 403
  `account_unavailable` at verify and 401 everywhere else.
- **18+ (Erlich)**: stays on day 13, as the tracker says. Until then the account exists
  but `GET /me` reports `consent_required: true`; day 13 adds the consent step and must
  block everything else until it is done (CLAUDE.md rule 4).
- **Store-reviewer account (Erlich)**: off by default. With `REVIEWER_LOGIN_ENABLED=true`
  exactly one address, `REVIEWER_EMAIL`, on an allowlisted university domain, signs in
  with a fixed 6-digit `REVIEWER_CODE`. Settings refuse to start if the flag is on without
  both. No code is emailed to that address. Guessing is capped by the verify limit (10 an
  hour per email). Each use logs `reviewer_login`. The address should be a mailbox the
  team controls, so it can never be a real student's.
- **Verify limits**: 10 tries an hour per email and 60 per IP, on top of 5 tries per code.
  All failures get the same `400 invalid_code`.
- **Not yet**: passkeys (the plan's main login; no tracker day yet); the plan's
  "known-device check" on email-code sign-in; an email to the student on token reuse or a
  new device; the Devices screen and "log out everywhere"; re-authentication before
  sensitive actions; a CAPTCHA after 3 failures from one IP. `ip_prefix` comes from the
  socket until day 10 adds the trusted proxy header. Expired `sessions` rows are not
  cleaned up yet.
- **Plan update needed**: add `expires_at` to `sessions` in the security plan.

## 2026-12-18: Staging and the week 2 review (draft)

- **Host (Erlich)**: Render, Singapore region: a Docker web service, managed Postgres 16
  (pgvector) and Render Key Value, all described in `render.yaml` and reachable only over
  Render's private network. Chosen over Fly.io, Google Cloud and AWS for the least setup
  for one developer; everything is Docker, so moving later is straightforward. The
  security plan names RDS or Cloud SQL "or similar"; production hosting is decided before
  the pilot, together with KMS for envelope encryption.
- **Deploying (Erlich)**: Claude prepares the files and checks; Erlich creates the
  account and applies the Blueprint. Render generates staging's `AUTH_HMAC_KEY` and
  `JWT_SECRET`, so no secret passes through chat or the repo.
- **Plans**: web service and Key Value on the free plan. Postgres was first on the
  smallest paid plan, because a free database is deleted after 30 days; changed to the
  free plan the same day (Erlich), see "Staging database on the free plan" below. The
  free web service sleeps when idle, which is fine for staging.
- **Migrations at start**: `start.sh` runs `alembic upgrade head` and the seed before
  uvicorn, because Render's pre-deploy command needs a paid web service. This is safe with
  one instance; with several, move it to a pre-deploy step or CI.
- **Deploy trigger**: `main` only, after CI passes (`autoDeployTrigger: checksPass`).
- **Client IP**: new `FORWARDED_HOPS` setting (0 locally, 1 on Render): the Nth
  `X-Forwarded-For` entry from the right, so a client cannot forge its address by adding
  entries. Render's docs do not describe its header; confirm on day 12 from
  `sessions.ip_prefix`. uvicorn's own proxy handling is off.
- **TLS to the database**: `DATABASE_SSLMODE=require` (added to `DATABASE_URL` unless it
  already sets sslmode). Render's internal certificate is self-signed, so the link is
  encrypted but the server is not verified. Redis stays plain `redis://` on the private
  network for staging; it holds only expiring counters keyed by hashes.
- **Email (Erlich)**: none on staging until day 12. `/auth/request-code` answers 503
  there until then.
- **Staging data**: fake accounts plus the developer's own, which day 12 needs to sign in
  from the phone. No student pilot data, ever.
- **Review fixes** (`docs/security-review.md`): `/openapi.json` is now off in production
  like `/docs`; every response carries `Cache-Control: no-store` and basic security
  headers, plus HSTS on staging and production; a log processor redacts known sensitive
  keys; the container runs as a non-root user.
- **Before the pilot** (from the review): passkeys, the known-device check, separate
  database roles for the app and migrations, Redis TLS, log retention and alerting, and a
  CAPTCHA after repeated failures each need a tracker day.
- **Repo setting to change**: require the `mobile` CI check on `main`, not only `backend`.

## 2026-12-18: Staging database on the free plan

- **Decision (Erlich)**: `kindred-staging-db` uses Render's free Postgres plan instead of
  the smallest paid one, so staging costs nothing.
- **Trade-off**: a free database expires 30 days after creation and is deleted 14 days
  later with its data; it has 1 GB, no backups, and only one may be active per workspace.
  Staging holds fake data only (CLAUDE.md rule 8), so the database is recreated when it
  expires instead of kept: steps in `docs/staging.md`, "When the free database expires".
- **Revisit**: when staging needs data that survives a month (for example a shared
  test set for store reviewers), or before production, which never uses the free plan.

## 2026-12-18: The app's API client (day 11, draft)

- **Types**: generated by `openapi-typescript` (pinned, dev only) from a committed schema
  file, `mobile/src/api/openapi.json`, written by `backend/app/openapi.py`. Not from a
  running server: staging deploys only after merge, so a pull request that changes the
  API could not regenerate its own types from it. A backend test fails on a stale schema
  file and the mobile CI job fails on stale types (`npm run api:types:check`).
- **TypeScript 6**: `openapi-typescript` 7.13 asks for TypeScript 5 as a peer; an npm
  `overrides` entry gives it the app's TypeScript 6. Its output was checked to type-check.
  Drop the override when it supports 6.
- **Client**: our own small wrapper over `fetch`, typed from the generated `paths`, rather
  than a client library. 15-second default timeout (70 seconds for the health check, as
  free staging takes up to a minute to wake); errors are an `ApiError` with a kind
  (`network`, `timeout`, `cancelled`, `http`, `bad_response`) and the backend's short code.
  Responses are typed but not validated at run time; add validation where an answer feeds
  something risky.
- **Refresh**: on a 401 the client refreshes once and retries. Concurrent 401s share one
  refresh call, because sending one refresh token twice counts as reuse on the backend and
  revokes the whole session. A refused refresh clears the tokens; a network failure keeps
  them.
- **Token storage**: one `expo-secure-store` entry holding both tokens (so they are never
  out of step), `AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY` on iOS (no iCloud sync, no restore to
  another phone), excluded from Android auto backup by the library's config plugin. The
  web preview keeps tokens in memory only, never `localStorage`.
- **Settings per build**: `eas.json` sets `EXPO_PUBLIC_APP_ENV` per profile (development and
  preview: staging; production: production). Addresses live in `src/config/parse.ts`;
  `EXPO_PUBLIC_API_URL` overrides one, for example a laptop backend. Only a `local` backend
  may use plain http. Production has no address yet, so a production build shows a
  settings error instead of quietly using staging, and so does a release build with no
  `EXPO_PUBLIC_APP_ENV`.
- **Where it shows**: a "Server" card on the Profile tab calls `/health` and shows the
  result, the environment and the host (tracker "done when").

## 2026-12-19: Login screens and staging email (day 12, draft)

- **Email provider (Erlich asked for a free one)**: Brevo's transactional HTTPS API on
  staging (`EMAIL_PROVIDER=brevo`). Render's free web services block outbound SMTP ports 25,
  465 and 587 (since September 2025), so SMTP from staging cannot work. Brevo's free plan
  needs only one verified sender address, no domain; Resend needs a verified domain.
  Locally it is still SMTP to Mailpit.
- **Deliverability**: a Gmail sender sent through Brevo often lands in junk, and the login
  screen says to check there. Before the pilot: a domain of our own with SPF and DKIM.
- **Missing key**: `EMAIL_PROVIDER=brevo` without `BREVO_API_KEY` does not stop the API
  from starting (that would take staging down during setup); sending answers 503 and logs
  `otp_email_failed` until the key is set.
- **App sign-in**: tokens go to `expo-secure-store` after `/auth/verify`; `/me` fills in the
  account. Offline at start, a student with tokens stays signed in. A refused refresh
  token returns to login. Logout revokes on the server when it can and always forgets the
  tokens on the phone.
- **Login states**: resend timer from the API's `resend_after_seconds`; offline, slow
  (sleeping staging), rate-limited, wrong-code and email-failure messages each say what to
  do next. No NetInfo package: "offline" is a request that got no answer.
- **Device label**: the manufacturer and model (`expo-device`) are sent as the session's
  `device_label`, for the devices screen later.

## 2026-12-19: Profile, tags and consent API (day 13, draft)

- **Ownership**: `/profile`, `/profile/tags` and `/consents` act only on the user in the
  access token; no route takes a user id, so there is no other profile to ask for. Tests
  cover a second student reading, editing, removing tags and withdrawing consent.
- **Consent first**: every profile and tag route answers 403 `consent_required` until the
  core consent with the 18+ confirmation exists (CLAUDE.md rule 4). The app shows a
  consent screen after the first sign-in.
- **Consent records**: per purpose (`core`, `llm_onboarding`, `analytics`), with the notice
  version and `granted_at`. Granting again for the same version is a no-op; a new version
  withdraws the old row and adds one; withdrawing keeps the row with `withdrawn_at`.
  Dating consent is refused here: it belongs to the separate opt-in screen. Only versions
  the backend knows are accepted (`2026-12-v1-draft`).
- **Notice text**: the app's short notice is a **draft** until the lawyer's review, and in
  English only. The security plan asks for Bangla and English before real students.
- **Profile fields**: display name (1 to 40 characters), department, year of study (1 to
  8), summary (500). Text is NFC-normalised with whitespace collapsed; control and
  invisible formatting characters are refused, except the zero-width joiners Bangla
  spelling needs. Big Five and photo keys cannot be set by the client.
- **Profile creation**: `GET /profile` is 404 until the first `PATCH`, which needs a display
  name. No empty rows for students who never set up a profile.
- **Tags**: students pick from a curated vocabulary (`GET /tags`, seeded by `app.seed` on
  every start, about 40 tags); they cannot invent tags, so nothing about orientation,
  religion, health or politics gets in. At most 30 per profile. Tags have only a slug;
  display labels (and Bangla labels) need a column before the profile screen (day 16).

## 2026-12-19: Tabs, look and Bangla (day 14, draft)

- **From the demo**: the theme already had the demo's colours; day 14 adds its type sizes
  (11 and 12 point) and the bottom bar's look (11 point bold labels, a soft `#ECE9F3` top
  line). The five tabs stay placeholders where the demo had nothing real yet.
- **Font**: the demo uses Plus Jakarta Sans; the app keeps the phone's system font for
  now. A custom font on Android needs one font family per weight (the app uses 600, 700
  and 800), and Plus Jakarta Sans has no Bangla letters, so Bangla would fall back to
  another font mid-sentence. Revisit with a font pair that covers Bangla (for example
  Hind Siliguri or Noto Sans Bengali next to the Latin font) after the demo.
- **Bangla line heights**: Android clips Bangla vowel signs when a fixed `lineHeight` is
  too tight. Line heights now come from `leading` in the theme (about 1.55 times the
  size). Mock data includes Bangla names, tags and text so every tab shows some.
- **Not checked by Claude**: rendering on a real Android phone. The README's "Bangla check"
  lists what to look at.

## 2026-12-19: Android build for the demo (day 15, draft)

- **Android only (Erlich)**: no iOS build or TestFlight for now.
- **Two profiles**: `preview` is a standalone APK on staging for the demo (no laptop
  needed); `development` is the dev client for coding. Both are internal APKs; both
  were already in `eas.json`, and a test now checks their backend and build type.
- **Permissions**: `android.blockedPermissions` removes location, phone-state, phone-number
  and contacts permissions even if a library asks for them (CLAUDE.md rule 2). Checked
  with a local `expo prebuild`: the manifest marks them removed, and `expo-secure-store`'s
  backup rules exclude the tokens from Android backups.
- **Staging wake-up**: free Render services sleep after 15 idle minutes; open `/health`
  before a demo.

## 2026-12-19: Demo sign-in on staging (draft)

- **Why**: Brevo's signup needs SMS verification, which failed, and the Android demo is
  tomorrow. Staging needs sign-in without an email provider.
- **What**: `DEMO_MODE` plus a fixed 6-digit `DEMO_CODE`. While it is on, every address on
  `DEMO_EMAIL_DOMAIN` (`student.aiub.edu`) signs in with the code and nothing is emailed.
  Built like the day 9 reviewer account: same rate limits, same constant-time compare,
  a warning log line (`demo_login`) on each use.
- **Never in production**: `Settings` refuses `DEMO_MODE` unless `APP_ENV` is staging,
  local or test, so production cannot start with it; the routes check `APP_ENV` again.
  Easy codes (`123456`, `111111`) are refused.
- **The code is not logged**, although the request asked for it: CLAUDE.md rule 5 says
  codes are never logged, and the code is already in Render's dashboard. Logs say
  `demo_code_requested` instead. Change only with a decision here.
- **Risk accepted for staging**: anyone with the code can sign in as any AIUB address, so
  staging keeps fake data only (rule 8) and demo mode goes off after the demo.

## 2026-12-19: Matching v1 for the demo (draft)

- **Scoring** (`app/services/scoring.py`): TF-IDF cosine over tags for interests, taste
  (music and film), study style and goals; Big Five similarity (1 - |a - b| / 16 per
  trait, per-mode trait weights) over the traits both students answered; department and
  year. Weighted per mode in `scoring_configs` (`friends-v1`, `study-v1`, seeded by
  `app.seed`). Plain code, no LLM. Explained with charts in `docs/matching.ipynb`.
- **TF-IDF before embeddings**: the tracker puts embeddings in pgvector after day 30.
  TF-IDF needs no model or API key, runs in milliseconds for a campus, and every number
  can be explained on a card. Swap the tag parts for embeddings later, as a new config.
- **Suggestions** are made on the first `GET /matches` of the day, stored in
  `match_suggestions` with `score_parts` (each part's similarity, weight and contribution,
  plus the shared tags) and up to three reasons, and kept 24 hours. Editing your own
  profile or tags makes new ones on the next ask. 1 in 10 is an exploration pick
  (`exploration_rate` 0.10), marked "Someone new".
- **Reasons are always kind**: personality reasons only when both score high (16+) on
  openness, conscientiousness, extraversion or agreeableness; never neuroticism or a low
  score. Cards never show emails or anyone's scores.
- **Who can be suggested**: active, same university, core consent (18+), a profile, and
  the mode not switched off. Friends and study are on by default; dating is not offered by
  `/matches`.
- **Demo students**: 30 made-up AIUB students (`app/seed_demo.py`, addresses
  `demo.<name>@student.aiub.edu`, which no real AIUB address looks like) from five
  archetypes. Seeded at start only while `DEMO_MODE` is on; never in production.
  Re-seeding resets edits to them. `python -m app.seed_demo --remove` deletes them.
- **"Say hi" and "Maybe later"** stay on the phone for now; `match_actions` comes with
  connections and chat.

## 2026-12-19: Profile screen and modes (day 16, draft)

- **Profile tab**: name, department and year (first save creates the profile), tags
  picked from the shared list in five groups (each tap saves), and mode switches. All
  stored on the server, so changes survive a restart or reinstall. Tag labels come from
  the API (`label`), so the app has no copy of the word list.
- **Modes** (`GET/PATCH /modes`): friends and study are on by default.
- **Dating**: off by default and never switchable from `PATCH /modes` (422
  `dating_needs_opt_in`) or `POST /consents`. It turns on only through
  `POST /modes/dating/opt-in`, from its own screen, with `i_understand: true`, which
  records the dating consent with the notice version. Switching it off withdraws that
  consent and deletes any `dating_profiles` row. No dating preferences are collected yet.
- **Draft**: the dating screen's text is a placeholder, like the privacy notice, until the
  lawyer's review and a Bangla version.

## 2026-12-19: Account deletion and data export (day 17, draft)

- **Real deletion, at once**: `DELETE /me` deletes the `users` row in one transaction; the
  foreign keys' `ON DELETE CASCADE` removes profile, tags, consents, modes, sessions,
  codes, suggestions (both directions), messages, memberships, dating profile and
  `user_keys` (crypto-shredding anything encrypted with them). Moderation records keep
  their row with the user set to NULL. No soft delete and no purge job, so nothing can be
  forgotten; `users.deleted_at` stays unused for now.
- **Proof without personal data**: a `data_requests` row (kind `delete`, completed),
  whose `user_id` becomes NULL with the account.
- **The test**: after deletion, every table is searched as text for the user's id, email
  and name; none is found.
- **App**: Profile, then Delete account, then a screen listing what goes; typing DELETE
  enables the button. If the server does not confirm, the student stays signed in and
  is told the account was not deleted.
- **Web page** for Google Play: `GET /account/delete` (public, plain HTML). Set
  `PRIVACY_CONTACT_EMAIL` to show an address for students without the app.
- **Export stub**: `GET /me/export` returns account, profile (Big Five included), tags,
  modes and every consent row, and records a completed `export` request. More is added
  as features store more.

## 2026-12-19: Crash reports, analytics and request ids (day 18, draft)

- **Sentry** in the backend (`sentry-sdk`) and the app (`@sentry/react-native`), both off
  until a DSN is set (`SENTRY_DSN` on Render; `EXPO_PUBLIC_SENTRY_DSN` in the build's
  env). Errors only: no performance tracing, session tracking, screenshots or view trees.
- **Scrubbed before it leaves** (CLAUDE.md rule 7). The backend collects no user info,
  cookies, headers, bodies, query strings or local variables, then drops what is left of
  the request and the user. The app drops user, extra and device context, and keeps only
  navigation breadcrumbs (touch breadcrumbs carry on-screen labels such as a match's
  name). Both replace emails, bearer tokens, JWTs and 6-digit codes in every remaining
  string. Names and chat text cannot be found by pattern, so nothing that holds them is
  kept. A backend test raises a real error with an email, a token and a code and checks
  the report sent.
- **Analytics**: none yet. The `analytics` consent purpose exists; any analytics SDK
  must check it first. Crash reports are not analytics, but they are scrubbed.
- **Request ids**: every response has `X-Request-ID`, which is on every log line and in
  crash reports. A well-formed id sent by the client is kept, anything else replaced.
- **EAS builds**: `SENTRY_DISABLE_AUTO_UPLOAD=true` in every profile, because there is no
  Sentry auth token on EAS; stack traces from release builds stay minified until source
  map upload is set up. Checked with a local `expo prebuild` (Sentry's Gradle step is
  added; the blocked permissions are still removed). An EAS build has not been run.

## 2026-12-19: LLM service layer and masking (day 19, draft)

- **Provider**: Anthropic's Messages API through the official Python SDK, called only
  from `backend/app/services/llm.py` (a test fails if any other module imports the SDK).
  Key in `ANTHROPIC_API_KEY` on Render, never in the app. Unset key: the layer raises
  `LlmUnavailableError` and callers fall back to the plain form (day 29).
- **Model** `claude-opus-5-5` (`LLM_MODEL`), at `effort: low`, `max_tokens` 1024: the
  task is one to three sentences. Server-side refusal fallback is on
  (`fallbacks: "default"`); a refusal that still comes back is never shown.
- **Prompts** are versioned files, `app/prompts/<name>/<version>.md`; `PROMPT_VERSIONS`
  picks the live one and every log line names it. Changing a prompt means a new file.
- **Masking** (CLAUDE.md rule 3), `app/services/masking.py`: the student's display name
  and each word of it, email, email local part and user id, then patterns for emails,
  student ids, UUIDs, Bangladeshi phone numbers, long digit runs (NID) and links. Only
  one student's last few answers go in a request, and only with their `llm_onboarding`
  consent. The tracker's check is `test_masked_fields_never_appear_in_the_request_payload`,
  which reads the request at the HTTP layer.
- **Known gap**: a name spelled differently from the profile (Bangla spelling of an
  English name, a nickname) and other people's names are not caught. Prompts ask about
  tastes and habits, not people. Revisit before the pilot.
- **Limits**: 8 s timeout (`LLM_TIMEOUT_SECONDS`) and one retry by the SDK, so a call
  can take up to about 16 s. Day 29's 8 s fallback should run its own clock.
- **Logs**: prompt version, model, input and output tokens, estimated cost in USD,
  duration and stop reason. Never the prompt or reply text.
- **Not wired to an endpoint yet.** Onboarding chat (day 21+) will call `word_step`.

## 2026-12-19: LLM cost estimate for the pilot (day 20, draft)

Assumptions: an onboarding of about 10 steps; each request about 500 input tokens
(prompt about 350, masked answers about 150) and about 150 output tokens (the reply plus
any thinking at low effort). List prices from Anthropic, USD per million tokens.

| Model | Per call | Per onboarding (10) | 500 students |
|---|---|---|---|
| claude-opus-5-5 ($4 in / $20 out) | $0.005 | $0.05 | about $25 |
| claude-haiku-5-5 ($0.10 / $0.50) | $0.000125 | $0.00125 | under $1 |

Retries and students who restart could double it; budget $50 for the pilot on the
current model. The real numbers come from the `llm_call` log lines once onboarding is
live: re-check after the first 20 students. Switching `LLM_MODEL` is a setting, not a
code change, but needs a quality check of the wording first.
