"""Crash and error reports to Sentry (day 18), with personal data scrubbed first.

Off unless SENTRY_DSN is set. CLAUDE.md rule 7: crash reports are scrubbed of email, names
and chat text before they leave the server. Three layers:

1. Collect less: no user info, cookies, headers, bodies, query strings or local variables
   (data_collection below), and no performance tracing.
2. scrub_event drops what is left of the request and the user, and blanks request bodies,
   extra data and breadcrumb data.
3. Every remaining string is passed through scrub_text: email addresses, bearer tokens,
   JWTs and 6-digit codes are replaced.

Names cannot be found by pattern, so nothing that holds them is sent: no bodies, no local
variables, no log arguments (logs never contain names anyway; app/core/logging.py).
"""

import logging
import re
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

from app.core.config import Settings

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
BEARER = re.compile(r"(?i)bearer\s+[\w.~+/=-]+")
JWT = re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]+")
CODE = re.compile(r"(?<!\d)\d{6}(?!\d)")

# Request fields kept: enough to group errors, nothing that can hold personal data.
KEEP_REQUEST = ("method", "url")


def scrub_text(value: str) -> str:
    value = EMAIL.sub("[email]", value)
    value = BEARER.sub("Bearer [token]", value)
    value = JWT.sub("[token]", value)
    return CODE.sub("[code]", value)


def _scrub(value: Any) -> Any:
    if isinstance(value, str):
        return scrub_text(value)
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub(v) for v in value]
    return value


def scrub_event(event: dict[str, Any], _hint: dict[str, Any] | None = None) -> dict[str, Any]:
    """Remove personal data from an event before it is sent. Returns the event."""
    event.pop("user", None)
    event.pop("extra", None)
    event.pop("server_name", None)  # nothing personal, but not needed either
    request = event.get("request")
    if isinstance(request, dict):
        kept = {k: request[k] for k in KEEP_REQUEST if k in request}
        if "url" in kept:
            kept["url"] = str(kept["url"]).split("?", 1)[0]
        event["request"] = kept
    for exc in (event.get("exception") or {}).get("values") or []:
        for frame in (exc.get("stacktrace") or {}).get("frames") or []:
            frame.pop("vars", None)
    breadcrumbs = event.get("breadcrumbs")
    crumbs = breadcrumbs.get("values") if isinstance(breadcrumbs, dict) else breadcrumbs
    for crumb in crumbs or []:
        crumb.pop("data", None)
    scrubbed: dict[str, Any] = _scrub(event)
    return scrubbed


def scrub_breadcrumb(crumb: dict[str, Any], _hint: dict[str, Any] | None = None) -> dict[str, Any]:
    crumb.pop("data", None)
    scrubbed: dict[str, Any] = _scrub(crumb)
    return scrubbed


OFF: Any = {"mode": "off"}


def init_crash_reports(settings: Settings) -> bool:
    """Start Sentry when SENTRY_DSN is set. Returns whether it started."""
    if settings.sentry_dsn is None:
        return False
    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.app_env,
        traces_sample_rate=0.0,  # no performance tracing: errors only
        data_collection={
            "user_info": False,
            "cookies": OFF,
            "http_headers": {"request": OFF},
            "http_bodies": [],
            "url_query_params": OFF,
            "stack_frame_variables": False,
            "database_query_data": False,
        },
        before_send=scrub_event,  # type: ignore[arg-type]
        before_breadcrumb=scrub_breadcrumb,
        # Error log lines become events; their arguments are already redacted by
        # app/core/logging.py, and scrub_event runs on them too.
        integrations=[LoggingIntegration(event_level=logging.ERROR)],
    )
    return True
