"""Structured logging with structlog.

App code logs with ``structlog.get_logger()`` and key-value pairs, never f-strings:

    log.info("profile_updated", user_id=user.id)

Standard-library loggers (uvicorn, SQLAlchemy later) go through the same processors,
so every line has the same shape. Never log emails, names, one-time codes, tokens or
chat text: see the privacy rules in CLAUDE.md.
"""

import logging
import sys
from collections.abc import MutableMapping
from typing import Any

import structlog
from structlog.types import Processor

from app.core.config import Settings

# Safety net (security plan): values under these keys are replaced before any line is
# written, in case one is ever logged by mistake. Logging them is still a bug.
SENSITIVE_KEYS = frozenset(
    {
        "access_token",
        "authorization",
        "code",
        "cookie",
        "email",
        "password",
        "refresh_token",
        "reviewer_code",
        "token",
    }
)
REDACTED = "[redacted]"


def redact_sensitive(
    _logger: object, _method: str, event: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    for key in event.keys() & SENSITIVE_KEYS:
        event[key] = REDACTED
    return event


def configure_logging(settings: Settings) -> None:
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        redact_sensitive,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    renderer: Processor = (
        structlog.processors.JSONRenderer()
        if settings.json_logs
        else structlog.dev.ConsoleRenderer()
    )

    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.format_exc_info,
                renderer,
            ],
        )
    )

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level)

    # Let uvicorn's loggers propagate to the root handler instead of printing their own way.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uv_logger = logging.getLogger(name)
        uv_logger.handlers = []
        uv_logger.propagate = True
