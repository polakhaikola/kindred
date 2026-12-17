import enum
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, pg_enum


class TagCategory(enum.StrEnum):
    INTEREST = "interest"
    MUSIC = "music"
    FILM = "film"
    WORK_STYLE = "work_style"
    GOAL = "goal"


class TagSource(enum.StrEnum):
    KIN = "kin"  # extracted from the onboarding chat, confirmed by the student
    USER = "user"  # added by the student


class Tag(Base):
    """Shared vocabulary for interests, taste and work style.

    No tag may describe orientation, religion, health or politics (security plan):
    the LLM's extraction schema only accepts tags from this table.
    """

    __tablename__ = "tags"
    __table_args__ = (CheckConstraint("slug = lower(slug)", name="slug_lowercase"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    category: Mapped[TagCategory] = mapped_column(pg_enum(TagCategory, "tag_category"))
    created_at: Mapped[CreatedAt]


class ProfileTag(Base):
    """A tag on a student's profile, with who added it."""

    __tablename__ = "profile_tags"
    __table_args__ = (CheckConstraint("weight BETWEEN 0 AND 1", name="weight_range"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[int] = mapped_column(
        ForeignKey("tags.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    source: Mapped[TagSource] = mapped_column(pg_enum(TagSource, "tag_source"))
    weight: Mapped[float] = mapped_column(server_default=text("1"))  # strength, 0 to 1
    created_at: Mapped[CreatedAt]
