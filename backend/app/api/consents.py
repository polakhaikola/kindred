"""Consent records (day 13): GET /consents, POST /consents, DELETE /consents/{purpose}.

Only the signed-in student's own consents; there is no way to name another user.
"""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, current_user
from app.core.db import get_session
from app.models import ConsentPurpose
from app.services import consents

router = APIRouter(prefix="/consents", tags=["consents"])

GrantablePurpose = Literal["core", "llm_onboarding", "analytics"]


class ConsentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    purpose: GrantablePurpose
    # The version of the notice the student was shown (GET /consents gives the current one).
    policy_version: str = Field(max_length=32)
    # Required true for "core": the pilot is 18+ only. Only the confirmation is stored.
    confirmed_18_plus: bool = False


class ConsentOut(BaseModel):
    purpose: ConsentPurpose
    policy_version: str
    confirmed_18_plus: bool
    granted_at: datetime


class ConsentsOut(BaseModel):
    current_policy_version: str
    active: list[ConsentOut]


def _out(row: object) -> ConsentOut:
    return ConsentOut.model_validate(row, from_attributes=True)


@router.get("")
def list_consents(
    me: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ConsentsOut:
    """The notice version to show, and the consents this student has given."""
    return ConsentsOut(
        current_policy_version=consents.CURRENT_POLICY_VERSION,
        active=[_out(c) for c in consents.active(session, me.user)],
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={422: {"description": "must_confirm_18_plus, unknown_policy_version or a bad field"}},
)
def grant_consent(
    body: ConsentIn,
    me: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> ConsentOut:
    """Give consent for one purpose, for the notice version shown. Giving it again for
    the same version changes nothing."""
    try:
        row = consents.grant(
            session,
            me.user,
            ConsentPurpose(body.purpose),
            body.policy_version,
            body.confirmed_18_plus,
        )
    except consents.ConsentError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=exc.code) from None
    session.commit()
    return _out(row)


@router.delete(
    "/{purpose}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"description": "no_active_consent"}},
)
def withdraw_consent(
    purpose: ConsentPurpose,
    me: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Withdraw consent for one purpose. The record stays, marked withdrawn."""
    if not consents.withdraw(session, me.user, purpose):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="no_active_consent")
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
