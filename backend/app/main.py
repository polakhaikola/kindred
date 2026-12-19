"""App factory. Routes live in app/api/, settings and logging in app/core/."""

from collections.abc import Awaitable, Callable

import structlog
from fastapi import FastAPI, Request, Response

from app.api import account, auth, consents, health, matches, me, modes, profile
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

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
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in headers.items():
            response.headers.setdefault(name, value)
        return response

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(me.router)
    app.include_router(account.router)
    app.include_router(consents.router)
    app.include_router(profile.router)
    app.include_router(matches.router)
    app.include_router(modes.router)

    structlog.get_logger(__name__).info("app_created", app_env=settings.app_env)
    return app
