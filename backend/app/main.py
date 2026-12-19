"""App factory. Routes live in app/api/, settings and logging in app/core/."""

import re
import uuid
from collections.abc import Awaitable, Callable

import sentry_sdk
import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api import account, auth, consents, health, matches, me, modes, profile
from app.core.config import Settings, get_settings
from app.core.crash_reports import init_crash_reports
from app.core.logging import configure_logging

# Client-sent request ids are kept only if they look like one (no log injection).
REQUEST_ID = re.compile(r"[A-Za-z0-9-]{8,64}")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)
    crash_reports = init_crash_reports(settings)

    app = FastAPI(
        title="Kindred API",
        version="0.1.0",
        # API docs and the schema only outside production (security plan, API8). The app's
        # TypeScript types come from the committed schema file instead (app/openapi.py).
        docs_url=None if settings.app_env == "production" else "/docs",
        openapi_url=None if settings.app_env == "production" else "/openapi.json",
        redoc_url=None,
    )
    app.state.settings = settings

    # Security headers (security plan, API8). Responses carry tokens and personal data,
    # so nothing may be cached; HSTS only where the app is served over HTTPS.
    headers = {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
    }
    if settings.app_env in ("staging", "production"):
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    @app.middleware("http")
    async def request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Every request gets an id (day 18): on each log line, in crash reports and in
        the X-Request-ID response header, so a problem a student reports can be found.
        A well-formed id sent by the client is kept; anything else is replaced."""
        incoming = request.headers.get("x-request-id", "")
        rid = incoming if REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        structlog.contextvars.bind_contextvars(request_id=rid)
        if crash_reports:
            sentry_sdk.get_isolation_scope().set_tag("request_id", rid)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.unbind_contextvars("request_id")
        response.headers["X-Request-ID"] = rid
        return response

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in headers.items():
            response.headers.setdefault(name, value)
        return response

    # CORS for the Expo web preview (settings.cors_origin_list). Added last so it is the
    # outermost middleware and answers preflights itself. The app sends bearer tokens, not
    # cookies, so credentials stay off.
    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origin_list),
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
            expose_headers=["X-Request-ID"],
            max_age=600,
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(me.router)
    app.include_router(account.router)
    app.include_router(consents.router)
    app.include_router(profile.router)
    app.include_router(matches.router)
    app.include_router(modes.router)

    structlog.get_logger(__name__).info(
        "app_created", app_env=settings.app_env, crash_reports=crash_reports
    )
    return app
