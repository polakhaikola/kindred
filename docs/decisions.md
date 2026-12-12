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
