"""The committed API schema (mobile/src/api/openapi.json) must match the code: the app's
TypeScript types are generated from it (tracker day 11)."""

from app.main import create_app
from app.openapi import SCHEMA_PATH, export_settings, schema_json


def test_committed_schema_matches_the_api() -> None:
    expected = schema_json(create_app(export_settings()))
    committed = SCHEMA_PATH.read_text(encoding="utf-8") if SCHEMA_PATH.exists() else ""

    assert committed == expected, (
        "mobile/src/api/openapi.json is out of date. From backend/ run "
        "`uv run python -m app.openapi`, then `npm run api:types` in mobile/, and commit both."
    )


def test_schema_lists_the_endpoints_the_app_uses() -> None:
    paths = create_app(export_settings()).openapi()["paths"]

    for path in ("/health", "/auth/request-code", "/auth/verify", "/auth/refresh", "/me"):
        assert path in paths
