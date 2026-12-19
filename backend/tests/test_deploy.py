"""Staging readiness (day 10): client IP behind a proxy, security headers, log redaction,
and the container and Blueprint files."""

import logging
from pathlib import Path

import pytest
import structlog
import yaml
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.api.deps import client_ip
from app.core.config import Settings
from app.core.logging import REDACTED, redact_sensitive
from app.main import create_app

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent


def request_from(settings: Settings, socket_ip: str, forwarded: str | None) -> Request:
    app = create_app(settings)
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "app": app, "headers": headers, "client": (socket_ip, 5000)})


# --- client IP ------------------------------------------------------------------------


def test_without_proxies_the_header_is_ignored(settings: Settings) -> None:
    # Locally anyone could send X-Forwarded-For; it must not change the rate-limit key.
    req = request_from(settings, "198.51.100.7", "203.0.113.9")
    assert client_ip(req) == "198.51.100.7"


@pytest.mark.parametrize(
    ("forwarded", "expected"),
    [
        ("203.0.113.9", "203.0.113.9"),  # the proxy appended the client's address
        ("6.6.6.6, 203.0.113.9", "203.0.113.9"),  # a forged entry on the left is ignored
        (" 6.6.6.6 ,203.0.113.9 ", "203.0.113.9"),
        ("", "10.0.0.2"),  # no usable header: the socket address
    ],
)
def test_behind_one_proxy_the_last_entry_is_the_client(
    settings: Settings, forwarded: str, expected: str
) -> None:
    req = request_from(settings.model_copy(update={"forwarded_hops": 1}), "10.0.0.2", forwarded)
    assert client_ip(req) == expected


def test_too_few_entries_fall_back_to_the_socket(settings: Settings) -> None:
    req = request_from(settings.model_copy(update={"forwarded_hops": 2}), "10.0.0.2", "1.2.3.4")
    assert client_ip(req) == "10.0.0.2"


def test_forged_header_cannot_dodge_the_ip_limit(settings: Settings) -> None:
    # A client rotating fake left-hand entries still lands on its real address.
    hopped = settings.model_copy(update={"forwarded_hops": 1})
    ips = {client_ip(request_from(hopped, "10.0.0.2", f"9.9.9.{i}, 203.0.113.9")) for i in range(5)}
    assert ips == {"203.0.113.9"}


# --- security headers -----------------------------------------------------------------


def test_responses_are_never_cached(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.headers["Cache-Control"] == "no-store"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" not in resp.headers  # local is plain HTTP


def test_errors_get_the_headers_too(client: TestClient) -> None:
    assert client.get("/no-such-route").headers["Cache-Control"] == "no-store"


def test_staging_sends_hsts(settings: Settings) -> None:
    with TestClient(create_app(settings.model_copy(update={"app_env": "staging"}))) as c:
        hsts = c.get("/health").headers["Strict-Transport-Security"]
    assert hsts.startswith("max-age=31536000")


def test_staging_keeps_docs_and_production_hides_them(settings: Settings) -> None:
    with TestClient(create_app(settings.model_copy(update={"app_env": "staging"}))) as c:
        assert c.get("/docs").status_code == 200  # fake data only, handy for testing
    with TestClient(create_app(settings.model_copy(update={"app_env": "production"}))) as c:
        assert c.get("/docs").status_code == 404
        assert c.get("/openapi.json").status_code == 404


# --- log redaction --------------------------------------------------------------------


def test_sensitive_keys_are_redacted() -> None:
    event = {"event": "oops", "email": "rafi@x.edu", "code": "123456", "user_id": "u1"}
    out = redact_sensitive(None, "info", event)
    assert out == {"event": "oops", "email": REDACTED, "code": REDACTED, "user_id": "u1"}


def test_redaction_runs_in_the_configured_logger(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    create_app(settings)  # configures logging
    logging.getLogger().addHandler(caplog.handler)
    caplog.set_level("INFO")
    structlog.get_logger("test").info("mistake", refresh_token="tok-abc", email="rafi@x.edu")
    assert "tok-abc" not in caplog.text
    assert "rafi@x.edu" not in caplog.text


# --- container and Blueprint ----------------------------------------------------------


def test_image_never_contains_env_files() -> None:
    ignored = (BACKEND / ".dockerignore").read_text().splitlines()
    assert ".env" in ignored and ".env.*" in ignored


def test_container_runs_as_a_non_root_user() -> None:
    lines = [ln.strip() for ln in (BACKEND / "Dockerfile").read_text().splitlines()]
    users = [ln.split()[1] for ln in lines if ln.startswith("USER ")]
    assert users and users[-1] not in ("root", "0")


def test_blueprint_holds_no_secret_values() -> None:
    blueprint = yaml.safe_load((REPO / "render.yaml").read_text())
    (web,) = [s for s in blueprint["services"] if s["type"] == "web"]
    env = {e["key"]: e for e in web["envVars"]}
    for key in ("AUTH_HMAC_KEY", "JWT_SECRET"):
        assert env[key] == {"key": key, "generateValue": True}
    assert env["APP_ENV"]["value"] == "staging"
    assert env["REVIEWER_LOGIN_ENABLED"]["value"] == "false"
    assert env["DATABASE_SSLMODE"]["value"] == "require"
    assert "REVIEWER_CODE" not in env
    # The email key is typed into the dashboard, never written here (day 12).
    assert env["EMAIL_PROVIDER"]["value"] == "brevo"
    for key in (
        "BREVO_API_KEY",
        "EMAIL_FROM",
        "DEMO_MODE",
        "DEMO_CODE",
        "SENTRY_DSN",
        "ANTHROPIC_API_KEY",
    ):
        assert env[key] == {"key": key, "sync": False}
    for svc in [*blueprint["services"], *blueprint["databases"]]:
        assert svc["region"] == "singapore"
        if svc.get("type") != "web":
            assert svc["ipAllowList"] == []  # private network only
