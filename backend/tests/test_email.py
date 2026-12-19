"""Email senders: Brevo's HTTPS API on staging (day 12), SMTP to Mailpit locally."""

import io
import json
import urllib.error
import urllib.request
from typing import Any

import fakeredis
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import get_session
from app.core.redis import get_redis
from app.main import create_app
from app.models import EmailVerification
from app.services.email import (
    BREVO_SEND_URL,
    BrevoEmailSender,
    EmailDeliveryError,
    SmtpEmailSender,
    make_sender,
)
from tests.test_models import DOMAIN, make_university

FAKE_KEY = "xkeysib-test-only-not-a-real-key"


def brevo_settings(settings: Settings, **overrides: object) -> Settings:
    values: dict[str, object] = {
        "email_provider": "brevo",
        "brevo_api_key": FAKE_KEY,
        "email_from": "Kindred <codes@example.com>",
        **overrides,
    }
    return Settings.model_validate({**settings.model_dump(), **values})


class FakeResponse(io.BytesIO):
    def __init__(self, status: int) -> None:
        super().__init__(b'{"messageId": "<1@brevo>"}')
        self.status = status


def capture_urlopen(
    monkeypatch: pytest.MonkeyPatch, status: int = 201, error: Exception | None = None
) -> list[tuple[urllib.request.Request, float]]:
    calls: list[tuple[urllib.request.Request, float]] = []

    def fake_urlopen(request: urllib.request.Request, timeout: float) -> FakeResponse:
        calls.append((request, timeout))
        if error is not None:
            raise error
        return FakeResponse(status)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return calls


def test_make_sender_picks_the_provider(settings: Settings) -> None:
    assert isinstance(make_sender(settings), SmtpEmailSender)
    assert isinstance(make_sender(brevo_settings(settings)), BrevoEmailSender)


def test_missing_brevo_key_fails_the_send_not_the_startup(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = capture_urlopen(monkeypatch)
    for key in (None, "  "):
        sender = make_sender(brevo_settings(settings, brevo_api_key=key))  # settings load
        with pytest.raises(EmailDeliveryError, match="BREVO_API_KEY"):
            sender.send("a@b.c", "s", "b")
    assert calls == [], "nothing is sent without a key"


def test_email_from_needs_an_address(settings: Settings) -> None:
    with pytest.raises(ValidationError, match="EMAIL_FROM"):
        brevo_settings(settings, email_from="Kindred")


def test_api_key_is_never_in_repr(settings: Settings) -> None:
    assert FAKE_KEY not in repr(brevo_settings(settings))


def test_brevo_posts_the_message_over_https(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = capture_urlopen(monkeypatch)

    BrevoEmailSender(brevo_settings(settings)).send(
        "rafi@student.aiub.edu", "Your Kindred sign-in code", "Your Kindred code is 123456"
    )

    (request, timeout) = calls[0]
    assert request.full_url == BREVO_SEND_URL
    assert request.full_url.startswith("https://")
    assert request.get_method() == "POST"
    assert request.get_header("Api-key") == FAKE_KEY
    assert timeout == 10
    assert isinstance(request.data, bytes)
    payload: dict[str, Any] = json.loads(request.data)
    assert payload == {
        "sender": {"email": "codes@example.com", "name": "Kindred"},
        "to": [{"email": "rafi@student.aiub.edu"}],
        "subject": "Your Kindred sign-in code",
        "textContent": "Your Kindred code is 123456",
    }


def test_sender_without_a_display_name(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = capture_urlopen(monkeypatch)
    sender = BrevoEmailSender(brevo_settings(settings, email_from="codes@example.com"))
    sender.send("a@b.c", "s", "b")
    data = calls[0][0].data
    assert isinstance(data, bytes)
    assert json.loads(data)["sender"] == {"email": "codes@example.com"}


def test_brevo_refusal_is_an_oserror(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    refused = urllib.error.HTTPError(BREVO_SEND_URL, 401, "Unauthorized", {}, None)  # type: ignore[arg-type]
    capture_urlopen(monkeypatch, error=refused)

    with pytest.raises(OSError):
        BrevoEmailSender(brevo_settings(settings)).send("a@b.c", "s", "b")


def test_unexpected_success_status_is_an_error(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture_urlopen(monkeypatch, status=204)
    with pytest.raises(EmailDeliveryError):
        BrevoEmailSender(brevo_settings(settings)).send("a@b.c", "s", "b")


def test_brevo_failure_on_request_code_is_a_503_and_leaves_no_code(
    settings: Settings, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_university(db_session)
    refused = urllib.error.HTTPError(BREVO_SEND_URL, 401, "Unauthorized", {}, None)  # type: ignore[arg-type]
    calls = capture_urlopen(monkeypatch, error=refused)
    app = create_app(brevo_settings(settings))
    fake = fakeredis.FakeRedis()
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[get_redis] = lambda: fake
    with TestClient(app) as client:
        resp = client.post("/auth/request-code", json={"email": f"rafi@{DOMAIN}"})

    assert resp.status_code == 503
    assert resp.json() == {"detail": "try_again_later"}
    assert len(calls) == 1
    assert db_session.scalar(select(func.count()).select_from(EmailVerification)) == 0
