"""The one module that talks to the LLM provider (day 19; CLAUDE.md "LLM").

- Only this module imports the Anthropic SDK; the app never holds the key.
- Prompts are versioned files in app/prompts/<name>/<version>.md; PROMPT_VERSIONS says
  which version is live. Changing a prompt means a new file and a version bump.
- A student's answers are masked (app/services/masking.py) before they are put in a
  request, and only with the student's llm_onboarding consent.
- 8 second timeout and one retry (the tracker's fallback switches to a plain form after
  8 s; day 29). Errors become LlmUnavailableError so callers have one thing to catch.
- Every call logs the prompt version, token counts and estimated cost, never the text.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path

import anthropic
import structlog
from anthropic import Anthropic, DefaultHttpxClient
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Consent, ConsentPurpose, Profile, User
from app.services.masking import Identity, mask

log = structlog.get_logger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
PROMPT_VERSIONS = {"word_step": "v1"}

# USD per million tokens, Claude API list prices for the models we may use. Used for the
# cost line in the logs; the provider's bill is the source of truth.
PRICES_PER_MTOK: dict[str, tuple[Decimal, Decimal]] = {
    "claude-opus-5-5": (Decimal("4"), Decimal("20")),
    "claude-sonnet-5-5": (Decimal("2"), Decimal("10")),
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
}
MAX_TOKENS = 1024  # one to three sentences; a deliberately short reply
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LlmError(Exception):
    """Base class: callers fall back to the plain form on any of these."""


class LlmUnavailableError(LlmError):
    """No key, timeout after the retry, or a provider error."""


class LlmConsentError(LlmError):
    """The student has not given (or has withdrawn) the llm_onboarding consent."""


class LlmRefusedError(LlmError):
    """The model declined to answer."""


@dataclass(frozen=True)
class LlmReply:
    text: str
    prompt: str  # "word_step/v1"
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


@cache
def load_prompt(name: str, version: str) -> str:
    if name not in PROMPT_VERSIONS or not version.startswith("v") or "/" in version:
        raise ValueError(f"unknown prompt {name}/{version}")
    return (PROMPTS_DIR / name / f"{version}.md").read_text(encoding="utf-8")


def cost_of(model: str, input_tokens: int, output_tokens: int) -> Decimal:
    price_in, price_out = PRICES_PER_MTOK.get(model, (Decimal(0), Decimal(0)))
    return (input_tokens * price_in + output_tokens * price_out) / Decimal(1_000_000)


def has_llm_consent(session: Session, user: User) -> bool:
    return bool(
        session.scalar(
            select(
                exists().where(
                    Consent.user_id == user.id,
                    Consent.purpose == ConsentPurpose.LLM_ONBOARDING,
                    Consent.withdrawn_at.is_(None),
                )
            )
        )
    )


ClientFactory = Callable[[Settings], Anthropic]


def default_client(settings: Settings) -> Anthropic:
    if settings.anthropic_api_key is None:
        raise LlmUnavailableError("ANTHROPIC_API_KEY is not set")
    return Anthropic(
        api_key=settings.anthropic_api_key.get_secret_value(),
        timeout=settings.llm_timeout_seconds,
        max_retries=1,  # retry once
        http_client=DefaultHttpxClient(),
    )


def word_step(
    session: Session,
    settings: Settings,
    user: User,
    step: str,
    purpose: str,
    answers: list[str],
    client_factory: ClientFactory = default_client,
) -> LlmReply:
    """Kin's wording for the next onboarding step, given the student's last answers."""
    if not has_llm_consent(session, user):
        raise LlmConsentError("llm_onboarding consent is missing")
    profile = session.get(Profile, user.id)
    who = Identity(
        display_name=profile.display_name if profile else None,
        email=user.email,
        user_id=user.id,
    )
    name, version = "word_step", PROMPT_VERSIONS["word_step"]
    system = load_prompt(name, version).format(step=step, purpose=purpose)
    masked = [mask(a, who) for a in answers[-6:]]  # the last few answers are enough
    content = "\n".join(f"- {a}" for a in masked) or "(no answers yet)"
    return _call(
        settings,
        client_factory,
        prompt=f"{name}/{version}",
        system=system,
        user_content=f"The student's answers so far:\n{content}",
    )


def _call(
    settings: Settings,
    client_factory: ClientFactory,
    prompt: str,
    system: str,
    user_content: str,
) -> LlmReply:
    client = client_factory(settings)
    model = settings.llm_model
    started = time.monotonic()
    try:
        response = client.beta.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": user_content}],
            # A short wording task: low effort keeps it fast and cheap.
            output_config={"effort": "low"},
            # On a policy decline, the API retries on a fallback model in the same call.
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
    except anthropic.APITimeoutError:
        log.warning("llm_failed", prompt=prompt, reason="timeout")
        raise LlmUnavailableError("timeout") from None
    except anthropic.APIConnectionError:
        log.warning("llm_failed", prompt=prompt, reason="connection")
        raise LlmUnavailableError("connection") from None
    except anthropic.APIStatusError as exc:
        log.warning("llm_failed", prompt=prompt, reason="status", status=exc.status_code)
        raise LlmUnavailableError(f"status {exc.status_code}") from None

    usage = response.usage
    cost = cost_of(response.model, usage.input_tokens, usage.output_tokens)
    log.info(
        "llm_call",
        prompt=prompt,
        model=response.model,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cost_usd=str(cost.quantize(Decimal("0.000001"))),
        duration_ms=round((time.monotonic() - started) * 1000),
        stop_reason=response.stop_reason,
    )
    if response.stop_reason == "refusal":
        raise LlmRefusedError(prompt)
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise LlmUnavailableError("empty reply")
    return LlmReply(
        text=text,
        prompt=prompt,
        model=response.model,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cost_usd=cost,
    )
