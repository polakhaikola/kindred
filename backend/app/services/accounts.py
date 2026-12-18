"""Accounts: created on the first verified sign-in (day 9)."""

from datetime import UTC, datetime

from sqlalchemy import exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Consent, ConsentPurpose, University, User


def get_or_create_user(
    session: Session, email: str, university: University, now: datetime | None = None
) -> tuple[User, bool]:
    """The account for a verified, normalized university email; (user, created).

    INSERT ... ON CONFLICT DO NOTHING, so two first sign-ins racing cannot fail or make two
    accounts (users.email is unique, case-insensitive).
    """
    now = now or datetime.now(UTC)
    inserted = session.scalar(
        insert(User)
        .values(university_id=university.id, email=email, email_verified_at=now)
        .on_conflict_do_nothing(index_elements=[User.email])
        .returning(User.id)
    )
    user = session.scalars(select(User).where(User.email == email)).one()
    if user.email_verified_at is None:
        user.email_verified_at = now
    return user, inserted is not None


def needs_core_consent(session: Session, user: User) -> bool:
    """True until the student has an active core consent with the 18+ confirmation
    (CLAUDE.md rule 4; the consent step itself is day 13)."""
    return not session.scalar(
        select(
            exists().where(
                Consent.user_id == user.id,
                Consent.purpose == ConsentPurpose.CORE,
                Consent.confirmed_18_plus.is_(True),
                Consent.withdrawn_at.is_(None),
            )
        )
    )
