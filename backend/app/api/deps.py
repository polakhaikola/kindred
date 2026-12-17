"""Shared FastAPI dependencies. Tests replace them with app.dependency_overrides."""

from fastapi import Request

from app.core.config import Settings
from app.services.email import EmailSender, SmtpEmailSender


def app_settings(request: Request) -> Settings:
    """The settings this app was created with (create_app), not a fresh read of the env."""
    settings: Settings = request.app.state.settings
    return settings


def email_sender(request: Request) -> EmailSender:
    return SmtpEmailSender(app_settings(request))
