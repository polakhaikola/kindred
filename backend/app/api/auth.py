"""Sign-in with a university email one-time code (day 8). Verifying it is day 9."""

import smtplib
from typing import Annotated, Literal

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy.orm import Session

from app.api.deps import app_settings, email_sender
from app.core.config import Settings
from app.core.db import get_session
from app.core.redis import get_redis
from app.core.security import HashPurpose, keyed_hash
from app.services import otp
from app.services.email import EmailSender
from app.services.rate_limit import Limit, RateLimitedError, hit

router = APIRouter(prefix="/auth", tags=["auth"])
log = structlog.get_logger(__name__)

# One code a minute per email (the app shows a resend timer), 5 an hour.
EMAIL_COOLDOWN = Limit("otp-email-minute", max_hits=1, window_seconds=60)
EMAIL_HOURLY = Limit("otp-email-hour", max_hits=5, window_seconds=3600)
# Generous per IP: many students share one campus Wi-Fi address.
IP_HOURLY = Limit("otp-ip-hour", max_hits=60, window_seconds=3600)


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
    responses={
        422: {"description": "Not a university email on the allowlist"},
        429: {"description": "Too many requests; see the Retry-After header"},
        503: {"description": "Email or rate limiting is unavailable; try again later"},
    },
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
    verified (day 9).
    """
    key = settings.auth_hmac_key
    ip = request.client.host if request.client else "unknown"
    try:
        hit(redis, IP_HOURLY, keyed_hash(key, HashPurpose.RATE_LIMIT_IP, ip))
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
    except RateLimitedError as exc:
        log.info("otp_rate_limited", limit=exc.limit.name)
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too_many_requests",
            headers={"Retry-After": str(exc.retry_after)},
        ) from None
    except RedisError as exc:
        # Fail closed: without counters there are no limits, so refuse.
        log.warning("rate_limit_unavailable", error=type(exc).__name__)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="try_again_later") from None

    try:
        otp.issue_code(session, key, sender, email)
    except (smtplib.SMTPException, OSError) as exc:
        session.rollback()
        # Exception type only: SMTP errors can echo the recipient address.
        log.warning("otp_email_failed", error=type(exc).__name__)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="try_again_later") from None
    session.commit()
    return RequestCodeOut(
        status="sent",
        expires_in_seconds=int(otp.CODE_TTL.total_seconds()),
        resend_after_seconds=EMAIL_COOLDOWN.window_seconds,
    )
