"""Crash reports (day 18): nothing personal leaves the server, and every request has an id."""

import logging
from collections.abc import Iterator
from typing import Any

import pytest
import sentry_sdk
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from app.core.config import Settings
from app.core.crash_reports import init_crash_reports, scrub_event, scrub_text
from app.main import create_app
from tests.test_auth_tokens_api import code_for
from tests.test_otp import FakeSender

EMAIL = "rafi@student.example.edu"
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl"


def test_scrub_text_replaces_emails_tokens_and_codes() -> None:
    text = f"failed for {EMAIL} with code 482913, auth Bearer abc.def and {JWT}"
    out = scrub_text(text)
    for secret in (EMAIL, "482913", "abc.def", JWT):
        assert secret not in out
    assert "[email]" in out and "[code]" in out and "[token]" in out


def test_scrub_event_keeps_only_what_groups_the_error() -> None:
    event: dict[str, Any] = {
        "user": {"id": "1", "email": EMAIL, "ip_address": "203.0.113.9"},
        "extra": {"display_name": "রুমানা"},
        "request": {
            "method": "PATCH",
            "url": f"https://api.test/profile?email={EMAIL}",
            "headers": {"Authorization": f"Bearer {JWT}"},
            "cookies": {"s": "1"},
            "data": {"display_name": "রুমানা"},
            "query_string": f"email={EMAIL}",
        },
        "exception": {
            "values": [
                {
                    "type": "ValueError",
                    "value": f"no profile for {EMAIL}",
                    "stacktrace": {"frames": [{"function": "f", "vars": {"name": "রুমানা"}}]},
                }
            ]
        },
        "breadcrumbs": {"values": [{"message": f"sent to {EMAIL}", "data": {"body": "hi"}}]},
        "tags": {"request_id": "abc12345"},
    }
    out = scrub_event(event)
    text = repr(out)
    for secret in (EMAIL, JWT, "রুমানা", "203.0.113.9", "hi"):
        assert secret not in text
    assert out["request"] == {"method": "PATCH", "url": "https://api.test/profile"}
    assert out["tags"] == {"request_id": "abc12345"}
    assert out["exception"]["values"][0]["type"] == "ValueError"


def test_no_dsn_means_no_reports(settings: Settings) -> None:
    assert init_crash_reports(settings) is False


class Capture(Transport):
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        for item in envelope.items:
            event = item.get_event()
            if event is not None:
                self.events.append(dict(event))


@pytest.fixture
def capture(settings: Settings) -> Iterator[tuple[TestClient, Capture]]:
    s = settings.model_copy(update={"sentry_dsn": SecretStr("https://public@example.invalid/1")})
    app = create_app(s)

    @app.get("/boom")
    def boom() -> None:
        raise ValueError(f"lookup failed for {EMAIL} with code 482913")

    transport = Capture()
    sentry_sdk.get_client().transport = transport
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, transport
    sentry_sdk.init(dsn=None)  # switch reporting off again for the other tests


def test_a_real_crash_reaches_the_report_scrubbed(capture: tuple[TestClient, Capture]) -> None:
    client, transport = capture
    resp = client.get(
        "/boom?email=" + EMAIL,
        headers={"Authorization": f"Bearer {JWT}", "X-Request-ID": "phone-req-1234"},
    )
    assert resp.status_code == 500
    sentry_sdk.flush()
    assert transport.events, "the crash was reported"
    event = transport.events[-1]
    text = repr(event)
    for secret in (EMAIL, JWT, "482913"):
        assert secret not in text
    assert "user" not in event
    assert set(event.get("request", {})) <= {"method", "url"}
    assert event["tags"]["request_id"] == "phone-req-1234"


def test_every_response_has_a_request_id(client: TestClient) -> None:
    first = client.get("/health").headers["X-Request-ID"]
    second = client.get("/health").headers["X-Request-ID"]
    assert len(first) == 32 and first != second


def test_a_well_formed_client_id_is_kept_and_a_bad_one_replaced(client: TestClient) -> None:
    kept = client.get("/health", headers={"X-Request-ID": "app-3f2a9c1d"})
    assert kept.headers["X-Request-ID"] == "app-3f2a9c1d"
    bad = client.get("/health", headers={"X-Request-ID": "x\nforged log line"})
    assert bad.headers["X-Request-ID"] != "x\nforged log line"


def test_log_lines_carry_the_request_id(
    api: TestClient, sender: FakeSender, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    logging.getLogger().addHandler(caplog.handler)
    code = code_for(api, sender)
    body = {"email": "rafi@student.example.edu", "code": code}
    api.post("/auth/verify", json=body, headers={"X-Request-ID": "trace-0001"})
    line = next(r for r in caplog.records if "signed_in" in r.getMessage())
    assert "trace-0001" in line.getMessage()
