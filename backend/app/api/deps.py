"""Shared FastAPI dependencies. Tests replace them with app.dependency_overrides."""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import get_session
from app.core.tokens import InvalidAccessTokenError, read_access_token
from app.models import User, UserStatus
from app.services.email import EmailSender, SmtpEmailSender
from app.services.sessions import family_is_live


def app_settings(request: Request) -> Settings:
    """The settings this app was created with (create_app), not a fresh read of the env."""
    settings: Settings = request.app.state.settings
    return settings


def email_sender(request: Request) -> EmailSender:
    return SmtpEmailSender(app_settings(request))


def client_ip(request: Request) -> str:
    """The caller's address, for rate limits and the session's IP prefix.

    Behind N trusted proxies (FORWARDED_HOPS) it is the Nth entry from the right of
    X-Forwarded-For: each proxy appends the address it saw, so the client can only forge
    entries further left. With no header, or too few entries, the socket address is used.
    """
    socket_ip = request.client.host if request.client else "unknown"
    hops = app_settings(request).forwarded_hops
    if hops == 0:
        return socket_ip
    entries = [e.strip() for e in request.headers.get("x-forwarded-for", "").split(",")]
    entries = [e for e in entries if e]
    return entries[-hops] if len(entries) >= hops else socket_ip


@dataclass(frozen=True)
class CurrentUser:
    user: User
    family_id: uuid.UUID  # the sign-in this request belongs to; logout revokes it


_bearer = HTTPBearer(auto_error=False)


def current_user(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentUser:
    """The signed-in user, or 401. Checks the JWT, then that the sign-in is still live
    and the account active, so logout and suspension work at once."""
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        detail="not_authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if creds is None:
        raise unauthorized
    try:
        claims = read_access_token(app_settings(request).jwt_secret, creds.credentials)
    except InvalidAccessTokenError:
        raise unauthorized from None
    user = session.get(User, claims.user_id)
    if (
        user is None
        or user.status != UserStatus.ACTIVE
        or not family_is_live(session, claims.user_id, claims.family_id)
    ):
        raise unauthorized
    return CurrentUser(user=user, family_id=claims.family_id)
