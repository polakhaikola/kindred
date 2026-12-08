# Kindred backend

Python 3.12+ and FastAPI, with Postgres 16 and pgvector.

## Local database (day 2)

Postgres 16 with pgvector runs in Docker. From this folder:

```bash
cp .env.example .env          # then set POSTGRES_PASSWORD (and DATABASE_URL to match)
docker compose up -d
docker compose ps             # wait until db shows "healthy"
docker compose exec db psql -U kindred -d kindred -c "SELECT '[1,2]'::vector;"
```

The last command should print `[1,2]`. The `vector` extension is created by
`docker/initdb/01-extensions.sql` the first time the data volume is made.

- Stop: `docker compose down`. Wipe all local data too: `docker compose down -v`.
- Postgres listens on `127.0.0.1` only. Change `POSTGRES_PORT` in `.env` if 5432 is taken.
- This database is for fake local data only.

## Coming next, per the 30-day tracker
- **Day 3**: FastAPI skeleton managed with uv: `app/api/`, `app/core/`, `app/models/`,
  `app/services/`, `tests/`; settings from the environment; structured logging;
  `GET /health`; ruff, mypy, pytest and pre-commit.
  Done when `pytest` passes and `/health` returns 200.
- **Day 4**: GitHub Actions running lint, type check and tests against Postgres.
