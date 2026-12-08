# Kindred backend

Python 3.12+ and FastAPI, with Postgres 16 and pgvector.

Nothing to run yet. Coming next, per the 30-day tracker:

- **Day 2**: `docker-compose.yml` with Postgres 16 + pgvector, and `.env.example`.
  Done when `docker compose up` runs and `SELECT '[1,2]'::vector;` works.
- **Day 3**: FastAPI skeleton managed with uv: `app/api/`, `app/core/`, `app/models/`,
  `app/services/`, `tests/`; settings from the environment; structured logging;
  `GET /health`; ruff, mypy, pytest and pre-commit.
  Done when `pytest` passes and `/health` returns 200.
- **Day 4**: GitHub Actions running lint, type check and tests against Postgres.
