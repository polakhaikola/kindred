from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, text
from sqlalchemy import Enum as SAEnum

from app.models import Base
from tests.conftest import run_alembic

# Every model's table and enum type; test_migrations_match_models checks they agree
# column by column with what the migrations build.
APP_TABLES = set(Base.metadata.tables)
APP_ENUMS = {
    col.type.name
    for table in Base.metadata.tables.values()
    for col in table.columns
    if isinstance(col.type, SAEnum) and col.type.name
}


def _tables(engine: Engine) -> set[str]:
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
        return {r[0] for r in rows} - {"alembic_version"}


def _enums(engine: Engine) -> set[str]:
    with engine.connect() as conn:
        return {r[0] for r in conn.execute(text("SELECT typname FROM pg_type WHERE typtype = 'e'"))}


def test_expected_counts() -> None:
    # 4 tables from day 6, 30 from day 7, email_verifications from day 8.
    # profile_embeddings waits for embeddings (day 31+); sessions come with day 9.
    assert len(APP_TABLES) == 35
    assert "dating_profiles" in APP_TABLES
    assert len(APP_ENUMS) == 21


def test_upgrade_head_creates_schema(db_engine: Engine) -> None:
    assert _tables(db_engine) == APP_TABLES
    assert _enums(db_engine) == APP_ENUMS
    with db_engine.connect() as conn:
        exts = {r[0] for r in conn.execute(text("SELECT extname FROM pg_extension"))}
    assert {"citext", "vector"} <= exts


def test_migrations_match_models(db_engine: Engine) -> None:
    # Same check as `alembic check`: a model change without a migration fails here.
    with db_engine.connect() as conn:
        ctx = MigrationContext.configure(
            conn, opts={"compare_type": True, "compare_server_default": True}
        )
        diff = compare_metadata(ctx, Base.metadata)
    assert diff == []


def test_downgrade_to_base_leaves_nothing_then_upgrades_again(db_engine: Engine) -> None:
    run_alembic(db_engine, "downgrade", "base")
    try:
        assert _tables(db_engine) == set()
        assert _enums(db_engine) == set()
    finally:
        run_alembic(db_engine, "upgrade", "head")
    assert _tables(db_engine) == APP_TABLES
