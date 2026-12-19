"""The LLM service layer (day 19). The tracker's check: a test proves masked fields never
appear in the request payload. The request is captured at the HTTP layer, exactly as it
would leave the server."""

import json
import uuid
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import httpx2
import pytest
import structlog
from anthropic import Anthropic, DefaultHttpxClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import ConsentPurpose, Profile, User
from app.services import consents, llm
from app.services.masking import Identity, mask
from tests.test_models import make_university

EMAIL = "nusrat.jahan@student.example.edu"
NAME = "Nusrat Jahan"
ANSWERS = [
    f"Hi, I'm {NAME}, ID 22-48213-2, email {EMAIL}",
    "Call me on +880 1712-345678 or 01812345678, NID 1987654321098",
    "I love lo-fi and cricket, my blog is https://nusrat.example.com/me",
    "nusrat here again, I study at night",
]
REPLY = {
    "id": "msg_test",
    "type": "message",
    "role": "assistant",
    "model": "claude-opus-5-5",
    "content": [{"type": "text", "text": "Nice! What music keeps you going at night?"}],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {"input_tokens": 400, "output_tokens": 30},
}


class Provider:
    """A fake Messages API at the HTTP layer: records every request it gets."""

    def __init__(self, answer: Callable[[httpx2.Request], httpx2.Response] | None = None):
        self.requests: list[httpx2.Request] = []
        self.answer = answer or (lambda _r: httpx2.Response(200, json=REPLY))

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return self.answer(request)

    def factory(self, settings: Settings) -> Anthropic:
        return Anthropic(
            api_key="test-only-key",
            timeout=settings.llm_timeout_seconds,
            max_retries=1,
            http_client=DefaultHttpxClient(transport=httpx2.MockTransport(self.handle)),
        )

    def payload(self, i: int = 0) -> dict[str, Any]:
        body: dict[str, Any] = json.loads(self.requests[i].content)
        return body


@pytest.fixture
def llm_settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"anthropic_api_key": SecretStr("test-only-key")})


@pytest.fixture
def student(db_session: Session) -> User:
    uni = make_university(db_session)
    user = User(university_id=uni.id, email=EMAIL)
    db_session.add(user)
    db_session.flush()
    db_session.add(Profile(user_id=user.id, display_name=NAME))
    consents.grant(
        db_session, user, ConsentPurpose.LLM_ONBOARDING, consents.CURRENT_POLICY_VERSION, False
    )
    db_session.flush()
    return user


def call(session: Session, settings: Settings, user: User, provider: Provider) -> llm.LlmReply:
    return llm.word_step(
        session,
        settings,
        user,
        step="music_and_movies",
        purpose="Find out what music and films they like.",
        answers=ANSWERS,
        client_factory=provider.factory,
    )


# --- masking: the tracker's check --------------------------------------------------------


def test_masked_fields_never_appear_in_the_request_payload(
    db_session: Session, llm_settings: Settings, student: User
) -> None:
    provider = Provider()
    reply = call(db_session, llm_settings, student, provider)
    assert reply.text.startswith("Nice!")
    raw = provider.requests[0].content.decode()
    payload = provider.payload()
    for secret in (
        EMAIL,
        "nusrat.jahan",
        NAME,
        "Nusrat",
        "Jahan",
        "22-48213-2",
        str(student.id),
        "1712-345678",
        "01812345678",
        "1987654321098",
        "nusrat.example.com",
    ):
        assert secret.lower() not in raw.lower(), secret
        assert secret.lower() not in json.dumps(payload, ensure_ascii=False).lower(), secret
    text = payload["messages"][0]["content"]
    for placeholder in ("[NAME]", "[EMAIL]", "[ID]", "[PHONE]", "[NUMBER]", "[LINK]"):
        assert placeholder in text
    assert "lo-fi and cricket" in text  # the useful part survives
    # The key travels in a header, never in the body.
    assert provider.requests[0].headers["authorization"] == "Bearer test-only-key"
    assert "test-only-key" not in raw


def test_mask_keeps_unrelated_words_and_handles_bangla() -> None:
    who = Identity(display_name="Ali", email="ali@student.example.edu", user_id=uuid.uuid4())
    assert mask("Quality time with Ali", who) == "Quality time with [NAME]"
    bangla = Identity(display_name="রুমানা", email="r1@x.edu", user_id=uuid.uuid4())
    assert mask("আমি রুমানা, গান ভালোবাসি", bangla) == "আমি [NAME], গান ভালোবাসি"


# --- the request ---------------------------------------------------------------------------


def test_the_request_uses_the_versioned_prompt_and_settings(
    db_session: Session, llm_settings: Settings, student: User
) -> None:
    provider = Provider()
    call(db_session, llm_settings, student, provider)
    payload = provider.payload()
    assert payload["model"] == "claude-opus-5-5"
    assert payload["max_tokens"] == llm.MAX_TOKENS
    assert payload["output_config"] == {"effort": "low"}
    assert payload["fallbacks"] == "default"
    assert "Step: music_and_movies" in payload["system"]
    assert payload["system"].startswith("You are Kin")
    assert llm.FALLBACK_BETA in provider.requests[0].headers["anthropic-beta"]


def test_every_call_logs_tokens_and_cost_but_no_text(
    db_session: Session, llm_settings: Settings, student: User
) -> None:
    with structlog.testing.capture_logs() as logs:
        reply = call(db_session, llm_settings, student, Provider())
    # 400 x $4 + 30 x $20 per million tokens
    assert reply.cost_usd == Decimal("0.0022")
    (line,) = [e for e in logs if e["event"] == "llm_call"]
    assert line["prompt"] == "word_step/v1"
    assert (line["input_tokens"], line["output_tokens"]) == (400, 30)
    assert line["cost_usd"] == "0.002200"
    text = repr(logs)
    assert "lo-fi" not in text and "Nice!" not in text and "nusrat" not in text.lower()


# --- consent and failures ------------------------------------------------------------------


def test_no_llm_consent_means_no_request(
    db_session: Session, llm_settings: Settings, student: User
) -> None:
    consents.withdraw(db_session, student, ConsentPurpose.LLM_ONBOARDING)
    provider = Provider()
    with pytest.raises(llm.LlmConsentError):
        call(db_session, llm_settings, student, provider)
    assert provider.requests == []


def test_without_a_key_the_llm_is_unavailable(
    db_session: Session, settings: Settings, student: User
) -> None:
    with pytest.raises(llm.LlmUnavailableError):
        llm.word_step(db_session, settings, student, "welcome", "Say hello.", [])


def test_a_timeout_is_retried_once_then_reported(
    db_session: Session, llm_settings: Settings, student: User
) -> None:
    def slow(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("too slow", request=request)

    provider = Provider(slow)
    with pytest.raises(llm.LlmUnavailableError, match="timeout"):
        call(db_session, llm_settings, student, provider)
    assert len(provider.requests) == 2  # the call and one retry


def test_a_server_error_is_retried_once_then_reported(
    db_session: Session, llm_settings: Settings, student: User
) -> None:
    provider = Provider(lambda _r: httpx2.Response(529, json={"type": "error"}))
    with pytest.raises(llm.LlmUnavailableError):
        call(db_session, llm_settings, student, provider)
    assert len(provider.requests) == 2


def test_a_refusal_is_not_shown_to_the_student(
    db_session: Session, llm_settings: Settings, student: User
) -> None:
    refused = {**REPLY, "content": [], "stop_reason": "refusal"}
    with pytest.raises(llm.LlmRefusedError):
        call(
            db_session,
            llm_settings,
            student,
            Provider(lambda _r: httpx2.Response(200, json=refused)),
        )


def test_unknown_prompts_and_odd_versions_are_refused() -> None:
    for name, version in (("nope", "v1"), ("word_step", "../secrets"), ("word_step", "x1")):
        with pytest.raises(ValueError):
            llm.load_prompt(name, version)


def test_only_the_llm_module_imports_the_sdk() -> None:
    from pathlib import Path

    app = Path(__file__).resolve().parents[1] / "app"
    importers = [
        str(p.relative_to(app))
        for p in app.rglob("*.py")
        if "import anthropic" in p.read_text() or "from anthropic" in p.read_text()
    ]
    assert importers == ["services/llm.py"]
