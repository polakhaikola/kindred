"""The signed-in student's own account (day 9). The profile is app/api/profile.py."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, current_user
from app.core.db import get_session
from app.models import Role, University
from app.services import accounts

router = APIRouter(tags=["me"])


class UniversityOut(BaseModel):
    id: uuid.UUID
    name: str


class MeOut(BaseModel):
    """Only what the app needs: an explicit output model, so new columns on users never
    leak by accident."""

    id: uuid.UUID
    email: str
    role: Role
    university: UniversityOut
    created_at: datetime
    # True until the 18+ confirmation and core consent are given (day 13).
    consent_required: bool


@router.get("/me", responses={401: {"description": "not_authenticated"}})
def get_me(
    me: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> MeOut:
    user = me.user
    uni = session.get_one(University, user.university_id)
    return MeOut(
        id=user.id,
        email=user.email,
        role=user.role,
        university=UniversityOut(id=uni.id, name=uni.name),
        created_at=user.created_at,
        consent_required=accounts.needs_core_consent(session, user),
    )
