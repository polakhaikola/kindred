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

## API (day 3)

Dependencies are managed with [uv](https://docs.astral.sh/uv/). From this folder:

```bash
uv sync                                              # install into .venv
uv run uvicorn app.main:create_app --factory --reload
curl http://127.0.0.1:8000/health                    # {"status":"ok"}
```

Interactive API docs are at http://127.0.0.1:8000/docs (turned off in production).
Settings come from environment variables, or from `.env` in this folder. Every setting is
listed in `.env.example`.

### Checks

```bash
uv run ruff check .          # lint
uv run ruff format .         # format
uv run mypy                  # strict type check
uv run pytest                # tests
```

Pre-commit runs the same checks, plus a block on committing any `.env` file. Install it
once from the repo root:

```bash
uv run --project backend pre-commit install
```

CI (`.github/workflows/ci.yml`) runs the same checks on every pull request, plus a
Postgres + pgvector service. See [`CONTRIBUTING.md`](../CONTRIBUTING.md).

### Layout

| Folder          | What goes there                                                  |
|-----------------|------------------------------------------------------------------|
| `app/api/`      | Routers, one module per area (`health.py` so far)                |
| `app/core/`     | Settings (`config.py`) and logging (`logging.py`)                |
| `app/models/`   | SQLAlchemy models (day 6)                                        |
| `app/services/` | Business logic; the LLM module goes here on day 19               |
| `tests/`        | pytest; tests never read your `.env`                             |

Log with `structlog.get_logger()` and key-value pairs. Logs are readable text locally
and JSON lines on staging and production. Never log emails, names, codes, tokens or chat
text.

## Coming next, per the 30-day tracker

- **Day 6**: SQLAlchemy models and the first Alembic migration.
