import datetime as dt
import enum
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Identity, SmallInteger, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, pg_enum
from app.models.matching import Mode, mode_enum


class GroupFormedBy(enum.StrEnum):
    MATCHER = "matcher"
    USER = "user"


class GroupRole(enum.StrEnum):
    MEMBER = "member"
    HOST = "host"


class AnswerVisibility(enum.StrEnum):
    # No "public" for the pilot: answers are free text and can reveal a lot (security plan).
    CONNECTIONS = "connections"


class Group(Base):
    """A study or friends group of 3 to 5. Never a dating group."""

    __tablename__ = "groups"
    __table_args__ = (
        CheckConstraint("mode IN ('study', 'friends')", name="mode_not_dating"),
        CheckConstraint("max_size BETWEEN 3 AND 5", name="max_size_range"),
    )

    id: Mapped[UUIDPk]
    mode: Mapped[Mode] = mapped_column(mode_enum())
    name: Mapped[str] = mapped_column(Text)
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("courses.id", ondelete="SET NULL"), index=True
    )
    max_size: Mapped[int] = mapped_column(SmallInteger)
    formed_by: Mapped[GroupFormedBy] = mapped_column(pg_enum(GroupFormedBy, "group_formed_by"))
    created_at: Mapped[CreatedAt]


class GroupMember(Base):
    """Group membership. Leaving sets left_at, so the history is kept."""

    __tablename__ = "group_members"
    __table_args__ = (
        CheckConstraint("left_at IS NULL OR left_at >= joined_at", name="left_after_joined"),
    )

    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[GroupRole] = mapped_column(
        pg_enum(GroupRole, "group_role"), server_default=GroupRole.MEMBER.value
    )
    joined_at: Mapped[dt.datetime] = mapped_column(server_default=func.now())
    left_at: Mapped[dt.datetime | None]


class DailyQuestion(Base):
    """The question of the day."""

    __tablename__ = "daily_questions"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    date: Mapped[dt.date] = mapped_column(unique=True)
    prompt: Mapped[str] = mapped_column(Text)
    # Answering can add this tag to the profile.
    tag_id: Mapped[int | None] = mapped_column(
        ForeignKey("tags.id", ondelete="SET NULL"), index=True
    )


class DailyAnswer(Base):
    """A student's answer to the question of the day, shown to their connections."""

    __tablename__ = "daily_answers"

    question_id: Mapped[int] = mapped_column(
        ForeignKey("daily_questions.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    answer: Mapped[str] = mapped_column(Text)
    visibility: Mapped[AnswerVisibility] = mapped_column(
        pg_enum(AnswerVisibility, "answer_visibility"),
        server_default=AnswerVisibility.CONNECTIONS.value,
    )
    created_at: Mapped[CreatedAt]
