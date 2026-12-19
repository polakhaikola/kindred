"""Which matching modes a student has on (day 16): friends, study groups and dating.

Friends and study are on unless switched off. Dating is off until the student opts in on
its own screen, which records the dating consent; it can never be switched on in the same
request as the other modes, and never by default (tracker day 16, CLAUDE.md). Switching
dating off withdraws that consent and deletes any dating_profiles row.
"""

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import ConsentPurpose, DatingProfile, Mode, User, UserMode
from app.services import consents, matching


class ModeError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def current(session: Session, user: User) -> dict[Mode, bool]:
    return {mode: matching.mode_enabled(session, user, mode) for mode in Mode}


def _set(session: Session, user: User, mode: Mode, enabled: bool) -> None:
    stmt = insert(UserMode).values(user_id=user.id, mode=mode, enabled=enabled)
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=[UserMode.user_id, UserMode.mode], set_={"enabled": enabled}
        )
    )


def update(session: Session, user: User, changes: dict[Mode, bool]) -> dict[Mode, bool]:
    """Switch friends or study on or off, or dating off. Dating on: opt_in_dating."""
    if changes.get(Mode.DATING) is True:
        raise ModeError("dating_needs_opt_in")
    for mode, enabled in changes.items():
        if mode == Mode.DATING:
            dating_off(session, user)
        else:
            _set(session, user, mode, enabled)
    session.flush()
    return current(session, user)


def opt_in_dating(session: Session, user: User, policy_version: str) -> dict[Mode, bool]:
    """The deliberate opt-in: records the dating consent, then switches dating on."""
    try:
        consents.grant_dating(session, user, policy_version)
    except consents.ConsentError as exc:
        raise ModeError(exc.code) from None
    _set(session, user, Mode.DATING, True)
    session.flush()
    return current(session, user)


def dating_off(session: Session, user: User) -> None:
    _set(session, user, Mode.DATING, False)
    consents.withdraw(session, user, ConsentPurpose.DATING)
    session.execute(delete(DatingProfile).where(DatingProfile.user_id == user.id))
