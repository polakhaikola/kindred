"""Today's matches for one student: who can be suggested, scoring, and the stored
suggestions with their reasons (match_suggestions).

The scoring itself is plain code in app/services/scoring.py. Suggestions are made when a
student first asks for the day's matches, kept for SUGGESTION_TTL, and made again after
the student changes their own profile or tags (expire_for).

Who can be suggested: active students at the same university who have given the core
consent (18+), have a profile, and have not switched the mode off. Never the viewer.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import exists, select, update
from sqlalchemy.orm import Session

from app.models import (
    Consent,
    ConsentPurpose,
    MatchSuggestion,
    Mode,
    Profile,
    ProfileTag,
    ScoringConfig,
    Tag,
    TagCategory,
    User,
    UserMode,
    UserStatus,
)
from app.services import scoring

SUGGESTION_TTL = timedelta(hours=24)
DAILY_LIMIT = 10
MATCH_MODES = (Mode.FRIENDS, Mode.STUDY)  # dating has its own opt-in, later


class NoScoringConfigError(RuntimeError):
    """No active scoring_configs row for the mode: run app.seed."""


@dataclass(frozen=True)
class SuggestionView:
    suggestion: MatchSuggestion
    profile: Profile  # the candidate's


def mode_enabled(session: Session, user: User, mode: Mode) -> bool:
    """Friends and study are on unless switched off; dating is off unless switched on."""
    row = session.get(UserMode, (user.id, mode))
    return row.enabled if row is not None else mode in MATCH_MODES


def active_config(session: Session, mode: Mode) -> ScoringConfig:
    row = session.scalars(
        select(ScoringConfig).where(ScoringConfig.mode == mode, ScoringConfig.active)
    ).one_or_none()
    if row is None:
        raise NoScoringConfigError(mode.value)
    return row


def candidate_ids(session: Session, viewer: User, mode: Mode) -> list[uuid.UUID]:
    consented = exists().where(
        Consent.user_id == User.id,
        Consent.purpose == ConsentPurpose.CORE,
        Consent.confirmed_18_plus.is_(True),
        Consent.withdrawn_at.is_(None),
    )
    switched_off = exists().where(
        UserMode.user_id == User.id, UserMode.mode == mode, UserMode.enabled.is_(False)
    )
    query = (
        select(User.id)
        .join(Profile, Profile.user_id == User.id)
        .where(
            User.id != viewer.id,
            User.university_id == viewer.university_id,
            User.status == UserStatus.ACTIVE,
            consented,
            ~switched_off,
        )
    )
    if mode not in MATCH_MODES:  # an opt-in mode: only those who switched it on
        query = query.where(
            exists().where(
                UserMode.user_id == User.id, UserMode.mode == mode, UserMode.enabled.is_(True)
            )
        )
    return list(session.scalars(query))


def load_students(session: Session, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, scoring.Student]:
    """Profiles and tags for scoring, in two queries. No emails or names."""
    tags: dict[uuid.UUID, dict[TagCategory, set[str]]] = {}
    for user_id, slug, category in session.execute(
        select(ProfileTag.user_id, Tag.slug, Tag.category)
        .join(Tag, Tag.id == ProfileTag.tag_id)
        .where(ProfileTag.user_id.in_(user_ids))
    ):
        tags.setdefault(user_id, {}).setdefault(category, set()).add(slug)
    out = {}
    for p in session.scalars(select(Profile).where(Profile.user_id.in_(user_ids))):
        out[p.user_id] = scoring.Student(
            user_id=p.user_id,
            department=p.department,
            year_of_study=p.year_of_study,
            big5={t: getattr(p, f"big5_{t}") for t in scoring.TRAITS},
            tags={c: frozenset(s) for c, s in tags.get(p.user_id, {}).items()},
        )
    return out


def _fresh(session: Session, viewer: User, mode: Mode, now: datetime) -> list[SuggestionView]:
    rows = session.execute(
        select(MatchSuggestion, Profile)
        .join(Profile, Profile.user_id == MatchSuggestion.candidate_id)
        .join(User, User.id == MatchSuggestion.candidate_id)
        .where(
            MatchSuggestion.user_id == viewer.id,
            MatchSuggestion.mode == mode,
            MatchSuggestion.expires_at > now,
            User.status == UserStatus.ACTIVE,
        )
        .order_by(MatchSuggestion.is_exploration, MatchSuggestion.score.desc())
    )
    return [SuggestionView(s, p) for s, p in rows]


def suggestions_for(
    session: Session, viewer: User, mode: Mode, now: datetime | None = None
) -> list[SuggestionView]:
    """Today's suggestions for the viewer, made and stored on first ask. The viewer needs
    a profile (callers check)."""
    now = now or datetime.now(UTC)
    fresh = _fresh(session, viewer, mode, now)
    if fresh:
        return fresh

    config_row = active_config(session, mode)
    config = scoring.ModeConfig.from_row(
        config_row.version, config_row.weights, config_row.exploration_rate
    )
    ids = candidate_ids(session, viewer, mode)
    students = load_students(session, [viewer.id, *ids])
    if viewer.id not in students or not ids:
        return []
    matches = scoring.rank(
        students[viewer.id],
        [students[i] for i in ids if i in students],
        config,
        limit=DAILY_LIMIT,
        seed=f"{viewer.id}:{mode.value}:{now.date().isoformat()}",
    )
    for m in matches:
        session.add(
            MatchSuggestion(
                user_id=viewer.id,
                candidate_id=m.candidate.user_id,
                mode=mode,
                score=m.score,
                score_parts=stored_parts(m),
                reasons=m.reasons,
                is_exploration=m.is_exploration,
                config_id=config_row.id,
                shown_at=now,
                expires_at=now + SUGGESTION_TTL,
            )
        )
    session.flush()
    return _fresh(session, viewer, mode, now)


def stored_parts(match: scoring.Match) -> dict[str, object]:
    """score_parts as stored: each part's numbers, and the shared tags for the card."""
    parts: dict[str, object] = match.score_parts()
    parts["shared"] = {s.part: list(s.slugs) for s in match.shared}
    return parts


def expire_for(session: Session, user: User, now: datetime | None = None) -> None:
    """The student changed their profile or tags: make today's matches again on next ask."""
    now = now or datetime.now(UTC)
    session.execute(
        update(MatchSuggestion)
        .where(MatchSuggestion.user_id == user.id, MatchSuggestion.expires_at > now)
        .values(expires_at=now)
    )
