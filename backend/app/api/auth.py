"""Sign-in with a university email one-time code: request (day 8), verify, refresh and
logout (day 9)."""

import smtplib
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Literal

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, app_settings, client_ip, current_user, email_sender
from app.core.config import DEMO_ENVS, Settings
from app.core.db import get_session
from app.core.redis import get_redis
from app.core.security import HashPurpose, keyed_hash, same_hash
from app.models import UserStatus
from app.services import accounts, otp, sessions
from app.services.email import EmailSender
from app.services.rate_limit import Limit, RateLimitedError, hit

router = APIRouter(prefix="/auth", tags=["auth"])
log = structlog.get_logger(__name__)

# One code a minute per email (the app shows a resend timer), 5 an hour.
EMAIL_COOLDOWN = Limit("otp-email-minute", max_hits=1, window_seconds=60)
EMAIL_HOURLY = Limit("otp-email-hour", max_hits=5, window_seconds=3600)
# Generous per IP: many students share one campus Wi-Fi address.
IP_HOURLY = Limit("otp-ip-hour", max_hits=60, window_seconds=3600)
# Verify tries. Each code allows 5 tries by itself; these also cap the reviewer's fixed
# code, which has no per-code counter.
VERIFY_EMAIL_HOURLY = Limit("verify-email-hour", max_hits=10, window_seconds=3600)
VERIFY_IP_HOURLY = Limit("verify-ip-hour", max_hits=60, window_seconds=3600)

AUTH_RESPONSES: dict[int | str, dict[str, str]] = {
    429: {"description": "Too many requests; see the Retry-After header"},
    503: {"description": "Rate limiting or email is unavailable; try again later"},
}


@contextmanager
def rate_limited() -> Iterator[None]:
    """Turn limiter outcomes into responses: 429 over a limit, 503 when Redis is down."""
    try:
        yield
    except RateLimitedError as exc:
        log.info("rate_limited", limit=exc.limit.name)
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too_many_requests",
            headers={"Retry-After": str(exc.retry_after)},
        ) from None
    except RedisError as exc:
        # Fail closed: without counters there are no limits, so refuse.
        log.warning("rate_limit_unavailable", error=type(exc).__name__)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="try_again_later") from None


def is_reviewer(settings: Settings, email: str) -> bool:
    """The one store-reviewer address, and only while the flag is on."""
    return settings.reviewer_login_enabled and email == settings.reviewer_email


def is_demo_email(settings: Settings, email: str) -> bool:
    """Demo sign-in: an address on the demo domain while DEMO_MODE is on, never in
    production (checked again here, because settings copied in code skip validation)."""
    return (
        settings.demo_mode
        and settings.app_env in DEMO_ENVS
        and settings.demo_code is not None
        and email.rpartition("@")[2] == settings.demo_email_domain
    )


# --- request a code (day 8) ---------------------------------------------------------


class RequestCodeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254)


class RequestCodeOut(BaseModel):
    status: Literal["sent"]
    expires_in_seconds: int
    resend_after_seconds: int


@router.post(
    "/request-code",
    status_code=status.HTTP_202_ACCEPTED,
    responses={422: {"description": "Not a university email on the allowlist"}, **AUTH_RESPONSES},
)
def request_code(
    body: RequestCodeIn,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    redis: Annotated[Redis, Depends(get_redis)],
    sender: Annotated[EmailSender, Depends(email_sender)],
    settings: Annotated[Settings, Depends(app_settings)],
) -> RequestCodeOut:
    """Email a 6-digit sign-in code to a university address.

    The same call signs up and signs in: the account is created when the code is
    verified.
    """
    key = settings.auth_hmac_key
    sent = RequestCodeOut(
        status="sent",
        expires_in_seconds=int(otp.CODE_TTL.total_seconds()),
        resend_after_seconds=EMAIL_COOLDOWN.window_seconds,
    )
    with rate_limited():
        hit(redis, IP_HOURLY, keyed_hash(key, HashPurpose.RATE_LIMIT_IP, client_ip(request)))
        try:
            email = otp.normalize_email(body.email)
            otp.university_for(session, email)
        except otp.NotUniversityEmailError:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, detail="not_university_email"
            ) from None
        digest = otp.email_hash(key, email)
        hit(redis, EMAIL_COOLDOWN, digest)
        hit(redis, EMAIL_HOURLY, digest)

    if is_reviewer(settings, email):
        # The reviewer uses the fixed code; nothing is emailed. Same answer as for anyone.
        return sent
    if is_demo_email(settings, email):
        # Demo mode: nothing is emailed; the fixed DEMO_CODE works. The code itself is not
        # logged (CLAUDE.md rule 5): whoever runs the demo set it in the dashboard.
        log.info("demo_code_requested", hint="use the DEMO_CODE value")
        return sent
    try:
        otp.issue_code(session, key, sender, email)
    except (smtplib.SMTPException, OSError) as exc:
        session.rollback()
        # Exception type only: SMTP errors can echo the recipient address.
        log.warning("otp_email_failed", error=type(exc).__name__)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="try_again_later") from None
    session.commit()
    return sent


# --- verify, refresh, logout (day 9) ------------------------------------------------


class VerifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254)
    code: str = Field(max_length=16)
    device_label: str | None = Field(default=None, max_length=64)


class RefreshIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: str = Field(max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (the OAuth scheme name)
    expires_in: int
    refresh_token: str
    refresh_expires_in: int

    @classmethod
    def of(cls, pair: sessions.TokenPair) -> "TokenOut":
        return cls(
            access_token=pair.access_token,
            expires_in=pair.access_expires_in,
            refresh_token=pair.refresh_token,
            refresh_expires_in=pair.refresh_expires_in,
        )


def _invalid_code() -> HTTPException:
    # One answer for every failure: wrong, expired, used, locked, or not a university
    # email. The client cannot tell them apart, so neither can someone guessing.
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail="invalid_code")


@router.post(
    "/verify",
    responses={
        400: {"description": "invalid_code: wrong, expired or used code"},
        403: {"description": "account_unavailable: the account is suspended or deleted"},
        **AUTH_RESPONSES,
    },
)
def verify(
    body: VerifyIn,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    redis: Annotated[Redis, Depends(get_redis)],
    settings: Annotated[Settings, Depends(app_settings)],
) -> TokenOut:
    """Swap an emailed code for tokens. Creates the account on the first sign-in.

    Returns a 15-minute access token and a 30-day refresh token. Keep both in
    expo-secure-store, never AsyncStorage.
    """
    key = settings.auth_hmac_key
    ip = client_ip(request)
    with rate_limited():
        hit(redis, VERIFY_IP_HOURLY, keyed_hash(key, HashPurpose.RATE_LIMIT_IP, ip))
        try:
            email = otp.normalize_email(body.email)
        except otp.NotUniversityEmailError:
            raise _invalid_code() from None
        hit(redis, VERIFY_EMAIL_HOURLY, otp.email_hash(key, email))
    try:
        university = otp.university_for(session, email)
    except otp.NotUniversityEmailError:
        raise _invalid_code() from None

    # A fixed code for the one reviewer address, or for demo addresses in demo mode. Both
    # are capped by the per-email and per-IP limits above, having no per-code counter.
    fixed_code: SecretStr | None = None
    login_kind = None
    if is_reviewer(settings, email):
        fixed_code, login_kind = settings.reviewer_code, "reviewer_login"
    elif is_demo_email(settings, email):
        fixed_code, login_kind = settings.demo_code, "demo_login"
    if fixed_code is not None:
        ok = same_hash(body.code.encode(), fixed_code.get_secret_value().encode())
    else:
        result = otp.check_code(session, key, email, body.code)
        ok = result is otp.CheckResult.OK
        if not ok:
            session.commit()  # keep the failed-attempt count
            log.info("verify_failed", reason=result.value)
    if not ok:
        raise _invalid_code()

    user, created = accounts.get_or_create_user(session, email, university)
    if user.status != UserStatus.ACTIVE:
        session.commit()  # the code is used up either way
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="account_unavailable")
    pair = sessions.start_session(session, settings, user, body.device_label, ip)
    session.commit()
    if login_kind is not None:
        # Visible on purpose: this sign-in skipped the emailed code.
        log.warning(login_kind, user_id=str(user.id))
    log.info("signed_in", user_id=str(user.id), new_account=created)
    return TokenOut.of(pair)


@router.post(
    "/refresh",
    responses={401: {"description": "invalid_refresh_token: sign in again"}},
)
def refresh(
    body: RefreshIn,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(app_settings)],
) -> TokenOut:
    """Swap a refresh token for a new pair. The old refresh token stops working; using it
    again signs this device out everywhere it was copied to."""
    try:
        pair = sessions.rotate(session, settings, body.refresh_token, client_ip(request))
    except sessions.InvalidRefreshTokenError as exc:
        session.commit()  # a revoked family stays revoked
        log.info("refresh_failed", reason=exc.reason.value)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="invalid_refresh_token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    session.commit()
    return TokenOut.of(pair)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    me: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    """Sign this device out: its refresh token and access token stop working at once."""
    sessions.revoke_family(session, me.family_id)
    session.commit()
    log.info("signed_out", user_id=str(me.user.id))
