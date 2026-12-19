"""The signed-in student's own profile and tags (day 13).

Every function takes the user from the access token, never a user id from the request,
so one student can never read or change another's profile (security plan, API1).
"""

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Profile, ProfileTag, Tag, TagCategory, TagSource, User
from app.services import matching

MAX_TAGS = 30


class ProfileError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ProfileTagView:
    slug: str
    category: TagCategory
    source: TagSource


def get(session: Session, user: User) -> Profile | None:
    return session.get(Profile, user.id)


def update(session: Session, user: User, changes: dict[str, object]) -> Profile:
    """Apply the fields the student sent. Creates the profile on first save, which needs a
    display name."""
    profile = session.get(Profile, user.id)
    if profile is None:
        if not changes.get("display_name"):
            raise ProfileError("display_name_required")
        profile = Profile(user_id=user.id, display_name=str(changes["display_name"]))
        session.add(profile)
    for field, value in changes.items():
        setattr(profile, field, value)
    matching.expire_for(session, user)
    session.flush()
    session.refresh(profile)
    return profile


def tags_of(session: Session, user: User) -> list[ProfileTagView]:
    rows = session.execute(
        select(Tag.slug, Tag.category, ProfileTag.source)
        .join(ProfileTag, ProfileTag.tag_id == Tag.id)
        .where(ProfileTag.user_id == user.id)
        .order_by(Tag.category, Tag.slug)
    )
    return [ProfileTagView(slug=s, category=c, source=src) for s, c, src in rows]


def vocabulary(session: Session, category: TagCategory | None = None) -> list[Tag]:
    query = select(Tag).order_by(Tag.category, Tag.slug)
    if category is not None:
        query = query.where(Tag.category == category)
    return list(session.scalars(query))


def add_tag(session: Session, user: User, slug: str) -> tuple[ProfileTagView, bool]:
    """Add a tag from the shared vocabulary; (tag, added). Students cannot invent tags: the
    vocabulary is curated (no orientation, religion, health or politics)."""
    tag = session.scalars(select(Tag).where(Tag.slug == slug.strip().lower())).one_or_none()
    if tag is None:
        raise ProfileError("unknown_tag")
    existing = session.get(ProfileTag, (user.id, tag.id))
    if existing is not None:
        return ProfileTagView(tag.slug, tag.category, existing.source), False
    if len(tags_of(session, user)) >= MAX_TAGS:
        raise ProfileError("too_many_tags")
    session.execute(
        insert(ProfileTag)
        .values(user_id=user.id, tag_id=tag.id, source=TagSource.USER)
        .on_conflict_do_nothing()
    )
    matching.expire_for(session, user)
    return ProfileTagView(tag.slug, tag.category, TagSource.USER), True


def remove_tag(session: Session, user: User, slug: str) -> bool:
    """Remove one of this student's tags. False if they did not have it."""
    tag_id = session.scalar(select(Tag.id).where(Tag.slug == slug.strip().lower()))
    if tag_id is None:
        return False
    result = session.execute(
        delete(ProfileTag).where(ProfileTag.user_id == user.id, ProfileTag.tag_id == tag_id)
    )
    removed = bool(getattr(result, "rowcount", 0))
    if removed:
        matching.expire_for(session, user)
    return removed
