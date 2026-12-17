import enum
import uuid
from datetime import time

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, pg_enum


class SlotKind(enum.StrEnum):
    CLASS = "class"
    FREE = "free"
    BUSY = "busy"


class Course(Base):
    """Course catalogue per university."""

    __tablename__ = "courses"
    __table_args__ = (UniqueConstraint("university_id", "code"),)

    id: Mapped[UUIDPk]
    # Leading column of the unique constraint, so it needs no separate index.
    university_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT")
    )
    code: Mapped[str] = mapped_column(Text)  # e.g. "CSE220"
    title: Mapped[str] = mapped_column(Text)


class Enrollment(Base):
    """A course a student takes in a term. The term is in the key, so a retake is a new row."""

    __tablename__ = "enrollments"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    term: Mapped[str] = mapped_column(Text, primary_key=True)  # e.g. "2027-spring"
    section: Mapped[str | None] = mapped_column(Text)


class ScheduleSlot(Base):
    """A weekly time block, for "free at the same time" scoring.

    A timetable tells a stalker where someone will be: only the owner and the matcher
    may read these, never other students (security plan).
    """

    __tablename__ = "schedule_slots"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("ends_at > starts_at", name="ends_after_starts"),
    )

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int] = mapped_column(SmallInteger)  # 0 = Monday, as in Python date.weekday()
    starts_at: Mapped[time]
    ends_at: Mapped[time]
    kind: Mapped[SlotKind] = mapped_column(pg_enum(SlotKind, "slot_kind"))
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("courses.id", ondelete="SET NULL"), index=True
    )
