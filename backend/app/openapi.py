"""Write the API schema that the mobile app's TypeScript types are generated from.

    uv run python -m app.openapi        # from backend/; writes mobile/src/api/openapi.json

The file is committed. A backend test fails when it no longer matches the code, and the
mobile CI job fails when the generated types no longer match the file, so the app's types
cannot drift from the API (tracker day 11). After changing an endpoint or a model, run
this, then `npm run api:types` in mobile/.
"""

import json
import sys
from pathlib import Path

from fastapi import FastAPI

from app.core.config import Settings
from app.main import create_app

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "mobile" / "src" / "api" / "openapi.json"


def export_settings() -> Settings:
    """Placeholder settings: the schema does not depend on them, and exporting it should
    not need a database, Redis or a developer's .env."""
    return Settings(
        _env_file=None,
        app_env="test",
        database_url="postgresql://export@localhost/export",  # type: ignore[arg-type]
        auth_hmac_key="schema-export-only-not-a-real-key-000",  # type: ignore[arg-type]
        jwt_secret="schema-export-only-not-a-real-secret-0",  # type: ignore[arg-type]  # noqa: S106
    )


def schema_json(app: FastAPI) -> str:
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main() -> None:
    SCHEMA_PATH.write_text(schema_json(create_app(export_settings())), encoding="utf-8")
    print(f"wrote {SCHEMA_PATH}", file=sys.stderr)


if __name__ == "__main__":
    main()
