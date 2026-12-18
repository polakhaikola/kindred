"""Sign-in sessions: rotating refresh tokens, reuse detection, revocation (day 9).

Security plan: access tokens last 15 minutes; refresh tokens last 30 days, change on
every use and are stored only as keyed hashes in `sessions`. All tokens from one sign-in
share a family. Presenting a token that was already rotated means someone copied it, so
the whole family is revoked and both the thief and the student must sign in again.
"""

import enum
import ipaddress
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import exists, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import HashPurpose, keyed_hash
from app.core.tokens import ACCESS_TOKEN_TTL, issue_access_token
from app.models import AuthSession, User, UserStatus

log = structlog.get_logger(__name__)

REFRESH_TOKEN_TTL = timedelta(days=30)


class RefreshFailure(enum.StrEnum):
    UNKNOWN = "unknown"  # never issued (or a different key)
    REUSED = "reused"  # already rotated or revoked: treated as theft
    EXPIRED = "expired"
    INACTIVE_USER = "inactive_user"  # suspended or deleted since sign-in


class InvalidRefreshTokenError(Exception):
    def __init__(self, reason: RefreshFailure) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    access_expires_in: int
    refresh_expires_in: int


def ip_prefix(host: str | None) -> str | None:
    """The network, not the address: /24 for IPv4, /48 for IPv6. None if not an IP."""
    try:
        ip = ipaddress.ip_address(host or "")
    except ValueError:
        return None
    bits = 24 if ip.version == 4 else 48
    return str(ipaddress.ip_network(f"{ip}/{bits}", strict=False))


def _refresh_hash(settings: Settings, token: str) -> bytes:
    return keyed_hash(settings.auth_hmac_key, HashPurpose.REFRESH_TOKEN, token)


def _new_token(
    session: Session,
    settings: Settings,
    user_id: uuid.UUID,
    family_id: uuid.UUID,
    device_label: str | None,
    ip: str | None,
    now: datetime,
) -> TokenPair:
    refresh = secrets.token_urlsafe(32)  # 256 bits
    session.add(
        AuthSession(
            user_id=user_id,
            family_id=family_id,
            refresh_hash=_refresh_hash(settings, refresh),
            device_label=device_label,
            ip_prefix=ip_prefix(ip),
            created_at=now,
            expires_at=now + REFRESH_TOKEN_TTL,
        )
    )
    session.flush()
    return TokenPair(
        access_token=issue_access_token(settings.jwt_secret, user_id, family_id, now),
        refresh_token=refresh,
        access_expires_in=int(ACCESS_TOKEN_TTL.total_seconds()),
        refresh_expires_in=int(REFRESH_TOKEN_TTL.total_seconds()),
    )


def start_session(
    session: Session,
    settings: Settings,
    user: User,
    device_label: str | None = None,
    ip: str | None = None,
    now: datetime | None = None,
) -> TokenPair:
    """A new sign-in: a new family with its first refresh token. The caller commits."""
    now = now or datetime.now(UTC)
    return _new_token(session, settings, user.id, uuid.uuid4(), device_label, ip, now)


def revoke_family(session: Session, family_id: uuid.UUID, now: datetime | None = None) -> None:
    session.execute(
        update(AuthSession)
        .where(AuthSession.family_id == family_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now or datetime.now(UTC))
    )


def rotate(
    session: Session,
    settings: Settings,
    refresh_token: str,
    ip: str | None = None,
    now: datetime | None = None,
) -> TokenPair:
    """Swap a refresh token for a new pair; the old token stops working. The caller commits,
    also when this raises, so a revoked family stays revoked."""
    now = now or datetime.now(UTC)
    # Locked, so two refreshes racing with the same token cannot both get a new one.
    row = session.scalar(
        select(AuthSession)
        .where(AuthSession.refresh_hash == _refresh_hash(settings, refresh_token))
        .with_for_update()
    )
    if row is None:
        raise InvalidRefreshTokenError(RefreshFailure.UNKNOWN)
    if row.revoked_at is not None:
        revoke_family(session, row.family_id, now)
        # A security event (security plan): alert on these. No token in the log.
        log.warning("refresh_token_reuse", user_id=str(row.user_id))
        raise InvalidRefreshTokenError(RefreshFailure.REUSED)
    if row.expires_at <= now:
        raise InvalidRefreshTokenError(RefreshFailure.EXPIRED)
    user = session.get(User, row.user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        revoke_family(session, row.family_id, now)
        raise InvalidRefreshTokenError(RefreshFailure.INACTIVE_USER)

    row.revoked_at = now
    row.last_used_at = now
    return _new_token(session, settings, row.user_id, row.family_id, row.device_label, ip, now)


def family_is_live(
    session: Session, user_id: uuid.UUID, family_id: uuid.UUID, now: datetime | None = None
) -> bool:
    """True while this user's sign-in has an unrevoked, unexpired refresh token."""
    now = now or datetime.now(UTC)
    return bool(
        session.scalar(
            select(
                exists().where(
                    AuthSession.user_id == user_id,
                    AuthSession.family_id == family_id,
                    AuthSession.revoked_at.is_(None),
                    AuthSession.expires_at > now,
                )
            )
        )
    )
