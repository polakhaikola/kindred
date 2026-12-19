"""CORS for the Expo web preview: allowed origins get headers, others get none."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

WEB = "http://localhost:8081"


def preflight(client: TestClient, origin: str) -> dict[str, str]:
    r = client.options(
        "/auth/request-code",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    return dict(r.headers)


def test_web_preview_origin_is_allowed_by_default(client: TestClient) -> None:
    headers = preflight(client, WEB)
    assert headers.get("access-control-allow-origin") == WEB
    assert "access-control-allow-credentials" not in headers


def test_other_origin_gets_no_cors_headers(client: TestClient) -> None:
    headers = preflight(client, "https://evil.example")
    assert "access-control-allow-origin" not in headers


def test_simple_request_from_web_gets_allow_origin(client: TestClient) -> None:
    r = client.get("/health", headers={"Origin": WEB})
    assert r.headers.get("access-control-allow-origin") == WEB


def _settings(**overrides: object) -> Settings:
    return Settings(
        _env_file=None,
        database_url="postgresql+psycopg://t:t@localhost:5432/t_test",  # type: ignore[arg-type]
        auth_hmac_key="test-only-hmac-key-0123456789abcdef",  # type: ignore[arg-type]
        jwt_secret="test-only-jwt-secret-0123456789abcdef",  # type: ignore[arg-type]
        **overrides,  # type: ignore[arg-type]
    )


def test_empty_cors_origins_turns_cors_off() -> None:
    with TestClient(create_app(_settings(app_env="test", cors_origins=""))) as c:
        assert "access-control-allow-origin" not in preflight(c, WEB)


def test_staging_defaults_to_web_preview() -> None:
    assert _settings(app_env="staging").cors_origin_list == (WEB,)


def test_production_has_no_default_origin() -> None:
    assert _settings(app_env="production").cors_origin_list == ()


def test_list_is_parsed_and_trailing_slash_dropped() -> None:
    s = _settings(cors_origins=f"{WEB}/, http://localhost:19006")
    assert s.cors_origin_list == (WEB, "http://localhost:19006")


@pytest.mark.parametrize("bad", ["*", "localhost:8081", "http://x.example/path"])
def test_bad_origins_are_refused(bad: str) -> None:
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        _settings(cors_origins=bad)


def test_production_refuses_plain_http() -> None:
    with pytest.raises(ValueError, match="https"):
        _settings(app_env="production", cors_origins=WEB)
