# Contributing to Kindred

Short rules for anyone (people or Claude) changing this repo. Product and privacy rules
are in [`CLAUDE.md`](CLAUDE.md); read them before touching user data.

## Branches

- `main` only changes through pull requests. Direct pushes are blocked.
- Name branches `feature/<short-name>` for new work and `fix/<short-name>` for bug fixes,
  in lowercase with hyphens: `feature/email-otp`, `fix/refresh-token-reuse`.
- One branch per tracker day or smaller. Keep pull requests small enough to review in one
  sitting.

## Commits

- Subject line in the imperative, under about 72 characters: "Add GET /me", not "Added"
  or "Adding". Mention the tracker day when it helps: "(day 8)".
- A body is welcome when the why is not obvious from the diff.
- Before every commit, run `git status` and make sure no `.env`, key or token file is
  staged. Pre-commit refuses `.env` files, but check anyway.
- Install the hooks once from the repo root: `uv run --project backend pre-commit install`.

## Pull requests

- CI (`.github/workflows/ci.yml`) runs on every pull request: file checks, ruff, mypy,
  a Postgres + pgvector check, and pytest. The **backend** check must be green before
  merging.
- If CI fails, fix the code or the test. Never skip, disable or loosen a check to get a
  green tick.
- Say in the description what you checked and how, and anything you did not check.
- Every endpoint that touches user data needs a test for the "other user" case.
- Database changes go in a new Alembic migration. Never edit one that has already run.

## Decisions

Record decisions and anything where the code and the plans disagree in
[`docs/decisions.md`](docs/decisions.md).
