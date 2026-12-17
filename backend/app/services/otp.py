"""Email one-time codes: university allowlist, hashed storage, expiry, single use.

Rules (CLAUDE.md rule 5, security plan):
- Only emails whose domain is exactly a university's email_domain get a code.
- 6 digits, valid 10 minutes, 5 tries, works once. A new code replaces older ones.
- Stored only as keyed hashes; never logged, never returned by the API.
"""

import enum
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import structlog
from email_validator import EmailNotValidError, validate_email
from pydantic import SecretStr
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.security import HashPurpose, keyed_hash, same_hash
from app.models import EmailVerification, University
from app.services.email import EmailSender

log = structlog.get_logger(__name__)

CODE_DIGITS = 6
CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5


class NotUniversityEmailError(Exception):
    """Not a valid email, or its domain is not on the university allowlist."""


@dataclass(frozen=True)
class IssuedCode:
    university_id: str
    expires_at: datetime


class CheckResult(enum.StrEnum):
    OK = "ok"
    INVALID = "invalid"  # wrong code, or no code for this email
    EXPIRED = "expired"
    USED = "used"  # already used, or replaced by a newer code
    TOO_MANY_ATTEMPTS = "too_many_attempts"


def normalize_email(raw: str) -> str:
    """Syntax check and canonical lower-case form. Raises NotUniversityEmailError if invalid."""
    try:
        result = validate_email(raw.strip(), check_deliverability=False)
    except EmailNotValidError as exc:
        raise NotUniversityEmailError from exc
    return result.normalized.lower()


def email_hash(key: SecretStr, email: str) -> bytes:
    return keyed_hash(key, HashPurpose.EMAIL, email)


def _code_hash(key: SecretStr, email_digest: bytes, code: str) -> bytes:
    # Bound to the email, so a code only ever works for the address it was sent to.
    return keyed_hash(key, HashPurpose.OTP_CODE, email_digest, code)


def university_for(session: Session, email: str) -> University:
    domain = email.rsplit("@", 1)[1]
    uni = session.scalar(select(University).where(University.email_domain == domain))
    if uni is None:
        raise NotUniversityEmailError
    return uni


def issue_code(
    session: Session,
    key: SecretStr,
    sender: EmailSender,
    email: str,
    now: datetime | None = None,
) -> IssuedCode:
    """Create a code for a normalized university email and send it.

    The caller commits. If sending fails, the exception propagates and the caller rolls
    back, so no unusable code is left behind.
    """
    now = now or datetime.now(UTC)
    uni = university_for(session, email)
    digest = email_hash(key, email)

    # Older codes for this email stop working.
    session.execute(
        update(EmailVerification)
        .where(EmailVerification.email_hash == digest, EmailVerification.consumed_at.is_(None))
        .values(consumed_at=now)
    )

    code = f"{secrets.randbelow(10**CODE_DIGITS):0{CODE_DIGITS}d}"
    row = EmailVerification(
        email_hash=digest,
        code_hash=_code_hash(key, digest, code),
        created_at=now,
        expires_at=now + CODE_TTL,
    )
    session.add(row)
    session.flush()

    sender.send(
        to=email,
        subject="Your Kindred sign-in code",
        body=(
            f"Your Kindred code is {code}\n\n"
            "It works once and expires in 10 minutes.\n"
            "Never share it. Kindred will never ask you for this code.\n"
            "If you did not ask for it, you can ignore this email.\n"
        ),
    )
    # No email and no code in the log, only what happened.
    log.info("otp_issued", university_id=str(uni.id))
    return IssuedCode(university_id=str(uni.id), expires_at=row.expires_at)


def check_code(
    session: Session,
    key: SecretStr,
    email: str,
    code: str,
    now: datetime | None = None,
) -> CheckResult:
    """Check a code for a normalized email. Uses it up on success. The caller commits.

    Day 9's POST /auth/verify calls this and gives the client one generic error for
    every failure, so it cannot tell a wrong code from an expired one.
    """
    now = now or datetime.now(UTC)
    digest = email_hash(key, email)
    # Newest code for this email, locked so two parallel verifies cannot both use it.
    row = session.scalar(
        select(EmailVerification)
        .where(EmailVerification.email_hash == digest)
        .order_by(EmailVerification.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if row is None or not (len(code) == CODE_DIGITS and code.isascii() and code.isdigit()):
        return CheckResult.INVALID
    if row.consumed_at is not None:
        return CheckResult.USED
    if row.expires_at <= now:
        return CheckResult.EXPIRED
    if row.attempts >= MAX_ATTEMPTS:
        return CheckResult.TOO_MANY_ATTEMPTS
    if not same_hash(row.code_hash, _code_hash(key, digest, code)):
        row.attempts += 1
        session.flush()
        log.info("otp_check_failed", attempts=row.attempts)
        return CheckResult.INVALID
    row.consumed_at = now
    session.flush()
    log.info("otp_check_ok")
    return CheckResult.OK
