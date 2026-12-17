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
