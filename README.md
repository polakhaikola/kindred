# Kindred

Kindred helps university students in Bangladesh find friends, study partners and groups
through shared interests, music, movies and study style, not grades. Friendship and study
come first. Dating is a separate, explicit opt-in.

New students meet **Kin**, a chat-style onboarding guide that builds an editable tag
profile. The home screen ("Today") shows daily matches, groups, a question of the day and a
wellbeing check-in. Discover cards lead with *why you match*, and photos stay blurred until
both students connect.

## Repository layout

| Folder     | What lives there                                                      | Status        |
|------------|-----------------------------------------------------------------------|---------------|
| `backend/` | Python 3.12 + FastAPI API, Postgres 16 with pgvector                  | Day 3         |
| `mobile/`  | React Native + Expo app (TypeScript, expo-router, EAS builds)         | Day 5         |
| `docs/`    | Decision notes and links to the plans                                 | Started       |

This is the Day 1 skeleton: the folders, this README, and the project notes in
[`CLAUDE.md`](CLAUDE.md). Code arrives day by day, following the
[30-day tracker](https://claude.ai/artifact/FAPwFzRXGg4HNNCSQxhTub).

## How to run it

Each folder's README lists the steps that bring it to life:

- [`backend/README.md`](backend/README.md): Postgres + pgvector in Docker (`cd backend &&
  docker compose up -d`), then FastAPI with `GET /health` (day 3).
- [`mobile/README.md`](mobile/README.md): Expo app showing "Hello Kindred" on a low-end
  Android phone (day 5).

### Tools you will need

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Docker (for Postgres 16 + pgvector)
- Node.js LTS and npm
- An Expo account for EAS builds (no Mac needed for iOS builds)

## Working rules

- `main` only changes through pull requests.
- Never commit `.env` or any key. Copy `backend/.env.example` to `backend/.env` instead.
- Privacy rules are in [`CLAUDE.md`](CLAUDE.md#privacy-and-safety-rules). Read them before
  touching user data.
