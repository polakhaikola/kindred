"""Today's matches (GET /matches): the signed-in student's suggestions with "why you
match" reasons. Scoring: app/services/scoring.py; storage: app/services/matching.py.

Only ever the caller's own suggestions: there is no user id in the request. A card shows
the other student's display name, department, year, the tags they share with the caller
and the reasons; never their email, other tags or personality scores.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from app.api.profile import CONSENT_RESPONSES, Consented, DbSession
from app.models import Mode
from app.services import matching, profiles
from app.services.scoring import label

router = APIRouter(tags=["matches"])


class SharedTagsOut(BaseModel):
    part: Literal["interests", "taste", "study_style", "goals"]
    tags: list[str]  # slugs, rarest first
    labels: list[str]  # the same tags as words, for the card


class MatchOut(BaseModel):
    id: uuid.UUID  # the suggestion, for "Say hi" and "Maybe later" later
    display_name: str
    department: str | None
    year_of_study: int | None
    score: int  # 0 to 100, "in sync"
    reasons: list[str]  # "why you match", strongest first
    shared: list[SharedTagsOut]
    is_exploration: bool  # someone a little different, picked on purpose


class MatchesOut(BaseModel):
    mode: Literal["friends", "study"]
    mode_enabled: bool  # false: the student switched this mode off in Profile
    matches: list[MatchOut]


def _shared(score_parts: dict[str, object]) -> list[SharedTagsOut]:
    stored = score_parts.get("shared")
    if not isinstance(stored, dict):
        return []
    out = []
    for part in ("interests", "taste", "study_style", "goals"):
        tags = stored.get(part)
        if isinstance(tags, list) and tags:
            slugs = [str(t) for t in tags]
            out.append(SharedTagsOut(part=part, tags=slugs, labels=[label(t) for t in slugs]))
    return out


@router.get(
    "/matches",
    responses={
        **CONSENT_RESPONSES,
        404: {"description": "profile_not_found: set up your profile first"},
    },
)
def get_matches(
    me: Consented,
    session: DbSession,
    mode: Annotated[Literal["friends", "study"], Query()] = "friends",
) -> MatchesOut:
    """Your matches for today, best first, in friends or study mode."""
    if profiles.get(session, me.user) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="profile_not_found")
    match_mode = Mode(mode)
    if not matching.mode_enabled(session, me.user, match_mode):
        return MatchesOut(mode=mode, mode_enabled=False, matches=[])
    views = matching.suggestions_for(session, me.user, match_mode)
    session.commit()
    return MatchesOut(
        mode=mode,
        mode_enabled=True,
        matches=[
            MatchOut(
                id=v.suggestion.id,
                display_name=v.profile.display_name,
                department=v.profile.department,
                year_of_study=v.profile.year_of_study,
                score=round(v.suggestion.score * 100),
                reasons=list(v.suggestion.reasons),
                shared=_shared(v.suggestion.score_parts),
                is_exploration=v.suggestion.is_exploration,
            )
            for v in views
        ],
    )
