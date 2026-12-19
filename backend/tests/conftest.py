import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.main import create_app

pytest_plugins = ("tests.api_fixtures",)

BACKEND_DIR = Path(__file__).resolve().parents[1]
# Test-only key; never used outside tests.
TEST_HMAC_KEY = "test-only-hmac-key-0123456789abcdef"
TEST_JWT_SECRET = "test-only-jwt-secret-0123456789abcdef"


@pytest.fixture
def settings() -> Settings:
    # _env_file=None: app tests never read a developer's backend/.env.
    return Settings(
        _env_file=None,
        app_env="test",
        database_url="postgresql+psycopg://test:test@localhost:5432/kindred_test",  # type: ignore[arg-type]
        auth_hmac_key=TEST_HMAC_KEY,  # type: ignore[arg-type]
        jwt_secret=TEST_JWT_SECRET,  # type: ignore[arg-type]
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as c:
        yield c


# --- Database tests -----------------------------------------------------------------
#
# They run against a real Postgres, in a database whose name ends in "_test":
# - CI: DATABASE_URL already points at kindred_test on the Postgres service.
# - Locally: the server from DATABASE_URL (backend/.env) with "_test" added to the
#   database name, created on first use. Your development database is never touched.
# No server reachable: skipped locally, but a failure when KINDRED_REQUIRE_DB=1 (CI).


def _test_db_url() -> URL:
    url = make_url(Settings().database_url.get_secret_value())
    name = url.database or "kindred"
    return url if name.endswith("_test") else url.set(database=f"{name}_test")


def _ensure_database(url: URL) -> None:
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database}
            ).scalar()
            if not exists:
                # The name comes from our own settings and is checked above, not user input.
                conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    finally:
        admin.dispose()


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["configure_logger"] = False
    return cfg


def run_alembic(engine: Engine, action: str, revision: str) -> None:
    """Run `alembic upgrade|downgrade <revision>` on the test database."""
    cfg = alembic_config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        getattr(command, action)(cfg, revision)


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    url = _test_db_url()
    assert url.database is not None and url.database.endswith("_test"), url.database
    try:
        _ensure_database(url)
    except OperationalError as exc:
        if os.environ.get("KINDRED_REQUIRE_DB") == "1":
            raise
        pytest.skip(f"Postgres not reachable for database tests: {exc.orig}")
    engine = create_engine(url)
    # Start every test run from an empty database, then apply all migrations.
    run_alembic(engine, "downgrade", "base")
    run_alembic(engine, "upgrade", "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Iterator[Session]:
    """A session whose changes are rolled back after each test.

    session.rollback() inside a test only undoes back to the last savepoint, so a test
    can provoke an IntegrityError, roll back and keep going.
    """
    with db_engine.connect() as conn:
        outer = conn.begin()
        session = Session(bind=conn, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            outer.rollback()


# --- Redis ------------------------------------------------------------------------
#
# Most tests use fakeredis (in-process). real_redis talks to the server at REDIS_URL:
# skipped locally when none is running, a failure when KINDRED_REQUIRE_REDIS=1 (CI).


@pytest.fixture
def real_redis() -> Iterator[Redis]:
    url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    client = Redis.from_url(url, socket_connect_timeout=2)
    try:
        client.ping()
    except RedisError as exc:
        if os.environ.get("KINDRED_REQUIRE_REDIS") == "1":
            raise
        pytest.skip(f"Redis not reachable: {type(exc).__name__}")
    # A separate key prefix; tests only delete their own keys.
    yield client
    for key in client.scan_iter("rl:test-*"):
        client.delete(key)
    client.close()
