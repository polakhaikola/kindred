# Kindred: notes for Claude and contributors

Kindred is a campus friend and study-partner matching app for Bangladeshi university
students. One developer (Erlich) is building it, following a 30-day plan. Keep changes small
and scoped to the current day in the tracker.

## Plans (source of truth)

| Plan                         | Link                                                        |
|------------------------------|-------------------------------------------------------------|
| Database schema (28 tables)  | https://claude.ai/artifact/MceKzeK8L6wGzw1fxVEhTB           |
| Security and data protection | https://claude.ai/artifact/Gjs1ybxcwjKTr3aN2qWJa7           |
| iOS + Android build plan     | https://claude.ai/artifact/1N4ewcNZhKfXv9VVDQWS1t           |
| Day 1–30 tracker             | https://claude.ai/artifact/FAPwFzRXGg4HNNCSQxhTub           |

Several of these are still drafts. When code and plan disagree, ask before changing either,
and record the outcome in `docs/decisions.md`.

## Stack

- **Monorepo**: `backend/`, `mobile/`, `docs/`.
- **Backend**: Python 3.12+, FastAPI, SQLAlchemy 2.0, Alembic, Postgres 16 with pgvector in
  the same database. Tooling: uv, ruff, mypy, pytest, pre-commit.
  Layout (from day 3): `app/api/`, `app/core/`, `app/models/`, `app/services/`, `tests/`.
  Do not grow everything in `main.py`.
- **Mobile**: React Native + Expo, TypeScript, expo-router, EAS cloud builds. Android-first
  testing on a low-end phone. Tokens in `expo-secure-store`, never AsyncStorage. API types
  are generated from FastAPI's OpenAPI schema, never hand-written.
- **LLM**: only called from one backend module (from day 19). Prompts are versioned files.
  The app never holds LLM keys.

## Product decisions

- Friendship and study first. Dating is opt-in through a separate, deliberate screen.
- Personality: Big Five via the public-domain **Mini-IPIP** (20 items), stored as five
  `smallint` columns on `profiles`. Skipped means `NULL`, not zero. Scoring is plain code,
  never the LLM.
- No MBTI-based pairing. Matching is similarity-based with per-mode weights (friends, study
  groups, dating), stored in versioned `scoring_configs`.
- The onboarding flow is a state machine in code. The LLM only words the steps.
- Never "reject": Discover offers "Say hi" or "Maybe later". Photos are blurred until both
  connect.

## Privacy and safety rules

These are hard rules. Flag any change that would break one.

1. **Dating data lives in a separate `dating_profiles` table with encrypted columns.**
   Never put dating or orientation data in `profiles` or `users`.
2. **No GPS, phone number or national ID (NID)** is collected, ever.
3. **The LLM only receives masked data**: names, emails and IDs are removed before any
   request, for a single user's answers. A test must prove masked fields never reach the
   payload.
4. **Pilot is 18+ only.** Store the age confirmation with the consent record.
5. Sign-in is university-email one-time codes. Codes and refresh tokens are stored hashed,
   never logged.
6. Sensitive data (chats, dating, wellbeing) uses per-user envelope encryption so deleting a
   user can crypto-shred it. Account deletion must really remove personal data.
7. Analytics only after consent. Crash reports are scrubbed of email, names and chat text.
8. Staging gets fake data only. Never commit `.env` or keys; check `git status` before
   committing.

Legal basis: Bangladesh Personal Data Protection Act 2026.

## Working conventions

- Branches: `feature/<short-name>` or `fix/<short-name>`. `main` changes only through PRs.
- Database changes always go in a **new** Alembic migration. Never edit one that has run.
- Every endpoint that touches user data needs a test for the "other user" case.
- CI (from day 4) runs lint, type check and tests. Fix failures; never skip checks.
