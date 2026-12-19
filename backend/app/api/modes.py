"""Matching modes (day 16): GET/PATCH /modes and the separate dating opt-in.

Dating can only be switched on with POST /modes/dating/opt-in, which needs an explicit
confirmation and records the dating consent with the notice version. PATCH /modes refuses
to switch it on (422 dating_needs_opt_in) but can switch it off.
"""

from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.profile import CONSENT_RESPONSES, Consented, DbSession
from app.models import Mode
from app.services import consents, modes

router = APIRouter(prefix="/modes", tags=["modes"])


class ModesOut(BaseModel):
    friends: bool
    study: bool
    dating: bool
    # The notice version the dating opt-in screen must send.
    dating_policy_version: str


class ModesUpdate(BaseModel):
    """Only the modes sent change. dating may only be false here."""

    model_config = ConfigDict(extra="forbid")
    friends: bool | None = None
    study: bool | None = None
    dating: Literal[False] | None = None


class DatingOptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy_version: str = Field(max_length=40)
    # The student ticked "I understand dating is separate and optional" on its own screen.
    i_understand: Literal[True]


def _out(state: dict[Mode, bool]) -> ModesOut:
    return ModesOut(
        friends=state[Mode.FRIENDS],
        study=state[Mode.STUDY],
        dating=state[Mode.DATING],
        dating_policy_version=consents.CURRENT_POLICY_VERSION,
    )


@router.get("", responses=CONSENT_RESPONSES)
def get_modes(me: Consented, session: DbSession) -> ModesOut:
    """Your modes. Friends and study are on by default; dating is off."""
    return _out(modes.current(session, me.user))


@router.patch(
    "",
    responses={**CONSENT_RESPONSES, 422: {"description": "dating_needs_opt_in, or a bad field"}},
)
def update_modes(body: ModesUpdate, me: Consented, session: DbSession) -> ModesOut:
    """Switch friends or study on or off, or dating off (which withdraws its consent)."""
    changes = {Mode(k): v for k, v in body.model_dump(exclude_none=True).items()}
    state = modes.update(session, me.user, changes)
    session.commit()
    return _out(state)


@router.post(
    "/dating/opt-in",
    responses={
        **CONSENT_RESPONSES,
        422: {"description": "unknown_policy_version, or i_understand was not true"},
    },
)
def opt_in_dating(body: DatingOptIn, me: Consented, session: DbSession) -> ModesOut:
    """Switch dating on: only from the separate opt-in screen, with its consent recorded."""
    try:
        state = modes.opt_in_dating(session, me.user, body.policy_version)
    except modes.ModeError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=exc.code) from None
    session.commit()
    return _out(state)
