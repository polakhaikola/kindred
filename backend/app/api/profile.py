"""The signed-in student's own profile and tags (day 13).

GET/PATCH /profile, POST /profile/tags, DELETE /profile/tags/{slug}, GET /tags.

There is no route that takes a user id: every query filters by the user in the access
token, so a student can never read or edit another student's profile (security plan,
API1). All of it needs the core consent with the 18+ confirmation first (CLAUDE.md rule 4).
"""

from datetime import datetime
from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, current_user
from app.core.db import get_session
from app.core.text import clean_line, clean_paragraph
from app.models import TagCategory, TagSource
from app.services import accounts, profiles
from app.services.scoring import label

router = APIRouter(tags=["profile"])

CONSENT_RESPONSES: dict[int | str, dict[str, str]] = {
    401: {"description": "not_authenticated"},
    403: {"description": "consent_required: give the core consent (18+) first"},
}


def consented_user(
    me: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> CurrentUser:
    """The signed-in student, once they have confirmed 18+ and given the core consent."""
    if accounts.needs_core_consent(session, me.user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="consent_required")
    return me


Consented = Annotated[CurrentUser, Depends(consented_user)]
DbSession = Annotated[Session, Depends(get_session)]


class ProfileTagOut(BaseModel):
    slug: str
    label: str  # the tag as words, for the app
    category: TagCategory
    source: TagSource


class ProfileOut(BaseModel):
    display_name: str
    department: str | None
    year_of_study: int | None
    summary: str | None
    tags: list[ProfileTagOut]
    updated_at: datetime


class ProfileUpdate(BaseModel):
    """Only the fields sent are changed; send null to clear an optional one. Names and
    text may be Bangla, English or both."""

    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, min_length=1, max_length=40)
    department: str | None = Field(default=None, max_length=80)
    year_of_study: int | None = Field(default=None, ge=1, le=8)
    summary: str | None = Field(default=None, max_length=500)

    @field_validator("display_name", "department")
    @classmethod
    def _one_line(cls, value: str | None) -> str | None:
        return None if value is None else clean_line(value) or None

    @field_validator("summary")
    @classmethod
    def _paragraph(cls, value: str | None) -> str | None:
        return None if value is None else clean_paragraph(value) or None

    @model_validator(mode="after")
    def _name_cannot_be_cleared(self) -> Self:
        if "display_name" in self.model_fields_set and self.display_name is None:
            raise ValueError("display_name cannot be empty")
        return self


class TagIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str = Field(min_length=1, max_length=64)


class TagOut(BaseModel):
    slug: str
    label: str
    category: TagCategory


def _tag_out(tag: profiles.ProfileTagView) -> ProfileTagOut:
    return ProfileTagOut(**vars(tag), label=label(tag.slug))


def _profile_out(session: Session, me: CurrentUser) -> ProfileOut:
    profile = profiles.get(session, me.user)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="profile_not_found")
    return ProfileOut(
        display_name=profile.display_name,
        department=profile.department,
        year_of_study=profile.year_of_study,
        summary=profile.summary,
        tags=[_tag_out(t) for t in profiles.tags_of(session, me.user)],
        updated_at=profile.updated_at,
    )


@router.get(
    "/profile",
    responses={**CONSENT_RESPONSES, 404: {"description": "profile_not_found: not set up yet"}},
)
def get_profile(me: Consented, session: DbSession) -> ProfileOut:
    """Your own profile. 404 until the first PATCH sets a display name."""
    return _profile_out(session, me)


@router.patch(
    "/profile",
    responses={
        **CONSENT_RESPONSES,
        422: {"description": "display_name_required on the first save, or a bad field"},
    },
)
def update_profile(body: ProfileUpdate, me: Consented, session: DbSession) -> ProfileOut:
    """Change your own profile; the first save creates it and needs a display name."""
    changes = body.model_dump(include=body.model_fields_set)
    try:
        profiles.update(session, me.user, changes)
    except profiles.ProfileError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=exc.code) from None
    session.commit()
    return _profile_out(session, me)


@router.get("/tags", responses=CONSENT_RESPONSES)
def list_tags(
    me: Consented, session: DbSession, category: TagCategory | None = None
) -> list[TagOut]:
    """The shared tag vocabulary. Students pick from it; they cannot invent tags."""
    return [
        TagOut(slug=t.slug, label=label(t.slug), category=t.category)
        for t in profiles.vocabulary(session, category)
    ]


@router.post(
    "/profile/tags",
    status_code=status.HTTP_201_CREATED,
    responses={
        **CONSENT_RESPONSES,
        200: {"description": "Already on your profile", "model": ProfileTagOut},
        422: {"description": "unknown_tag or too_many_tags"},
    },
)
def add_tag(body: TagIn, me: Consented, session: DbSession, response: Response) -> ProfileTagOut:
    """Add a tag to your own profile (201), or confirm it is there already (200)."""
    try:
        tag, added = profiles.add_tag(session, me.user, body.slug)
    except profiles.ProfileError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=exc.code) from None
    session.commit()
    if not added:
        response.status_code = status.HTTP_200_OK
    return _tag_out(tag)


@router.delete(
    "/profile/tags/{slug}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**CONSENT_RESPONSES, 404: {"description": "tag_not_on_profile"}},
)
def remove_tag(slug: str, me: Consented, session: DbSession) -> Response:
    """Remove a tag from your own profile."""
    if not profiles.remove_tag(session, me.user, slug):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="tag_not_on_profile")
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
