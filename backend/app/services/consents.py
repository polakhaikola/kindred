"""Consent records (day 13): specific, versioned and withdrawable, per purpose.

The Bangladesh PDPA 2026 asks for clear, specific consent that can be withdrawn, with
proof of what was agreed to and when. Rows are never edited to grant again: withdrawing
sets withdrawn_at, and a new grant is a new row (see app/models/consent.py).

The core consent carries the pilot's 18+ confirmation (CLAUDE.md rule 4): only the
confirmation, never a birth date.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Consent, ConsentPurpose, User

# The version of the privacy notice and consent text the app shows. A draft until the
# lawyer's review (security plan); bump it whenever the text changes, in the app too.
CURRENT_POLICY_VERSION = "2026-12-v1-draft"
ACCEPTED_POLICY_VERSIONS = frozenset({CURRENT_POLICY_VERSION})

# Dating consent comes with the separate, deliberate dating opt-in screen (day 16 and
# later), never from this general consent flow.
GRANTABLE = frozenset(
    {ConsentPurpose.CORE, ConsentPurpose.LLM_ONBOARDING, ConsentPurpose.ANALYTICS}
)


class ConsentError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def active(session: Session, user: User) -> list[Consent]:
    return list(
        session.scalars(
            select(Consent)
            .where(Consent.user_id == user.id, Consent.withdrawn_at.is_(None))
            .order_by(Consent.granted_at)
        )
    )


def history(session: Session, user: User) -> list[Consent]:
    """Every consent row, withdrawn ones too, oldest first (for the data export)."""
    return list(
        session.scalars(
            select(Consent).where(Consent.user_id == user.id).order_by(Consent.granted_at)
        )
    )


def _active_for(session: Session, user: User, purpose: ConsentPurpose) -> Consent | None:
    return session.scalars(
        select(Consent).where(
            Consent.user_id == user.id,
            Consent.purpose == purpose,
            Consent.withdrawn_at.is_(None),
        )
    ).one_or_none()


def grant(
    session: Session,
    user: User,
    purpose: ConsentPurpose,
    policy_version: str,
    confirmed_18_plus: bool,
    now: datetime | None = None,
) -> Consent:
    """Record consent. Granting again for the same text is a no-op; granting for a newer
    text withdraws the old row and adds a new one, so the history stays."""
    if purpose not in GRANTABLE:
        raise ConsentError("purpose_not_available")
    return _grant(session, user, purpose, policy_version, confirmed_18_plus, now)


def grant_dating(
    session: Session, user: User, policy_version: str, now: datetime | None = None
) -> Consent:
    """The dating consent, given only on the separate, deliberate opt-in screen (day 16;
    app/services/modes.py). Never through POST /consents."""
    return _grant(session, user, ConsentPurpose.DATING, policy_version, False, now)


def _grant(
    session: Session,
    user: User,
    purpose: ConsentPurpose,
    policy_version: str,
    confirmed_18_plus: bool,
    now: datetime | None,
) -> Consent:
    if policy_version not in ACCEPTED_POLICY_VERSIONS:
        raise ConsentError("unknown_policy_version")
    if purpose == ConsentPurpose.CORE and not confirmed_18_plus:
        raise ConsentError("must_confirm_18_plus")
    now = now or datetime.now(UTC)

    current = _active_for(session, user, purpose)
    if current is not None:
        if current.policy_version == policy_version and (
            current.confirmed_18_plus or not confirmed_18_plus
        ):
            return current
        current.withdrawn_at = max(now, current.granted_at)

    row = Consent(
        user_id=user.id,
        purpose=purpose,
        policy_version=policy_version,
        confirmed_18_plus=confirmed_18_plus,
        granted_at=now,
    )
    try:
        with session.begin_nested():
            session.add(row)
    except IntegrityError:
        # Two grants raced; the other one won and is the active row.
        winner = _active_for(session, user, purpose)
        if winner is None:
            raise
        return winner
    return row


def withdraw(
    session: Session, user: User, purpose: ConsentPurpose, now: datetime | None = None
) -> bool:
    """Withdraw the active consent for a purpose. False if there was none."""
    current = _active_for(session, user, purpose)
    if current is None:
        return False
    now = now or datetime.now(UTC)
    current.withdrawn_at = max(now, current.granted_at)
    return True
