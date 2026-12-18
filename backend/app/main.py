"""App factory. Routes live in app/api/, settings and logging in app/core/."""

import structlog
from fastapi import FastAPI

from app.api import auth, health, me
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    app = FastAPI(
        title="Kindred API",
        version="0.1.0",
        # Interactive API docs only outside production.
        docs_url=None if settings.app_env == "production" else "/docs",
        redoc_url=None,
    )
    app.state.settings = settings
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(me.router)

    structlog.get_logger(__name__).info("app_created", app_env=settings.app_env)
    return app
