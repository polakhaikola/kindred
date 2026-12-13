import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt

BIG_FIVE = ("big5_o", "big5_c", "big5_e", "big5_a", "big5_n")


def _big5_check(column: str) -> CheckConstraint:
    # Mini-IPIP: 4 items per trait, each 1 to 5, so a trait scores 4 to 20.
    # NULL means the student skipped it, never zero.
    return CheckConstraint(f"{column} BETWEEN 4 AND 20", name=f"{column}_range")


class Profile(Base):
    """One per user: the editable result of onboarding.

    No dating or orientation data here (CLAUDE.md rule 1).
    """

    __tablename__ = "profiles"
    __table_args__ = (
        *(_big5_check(c) for c in BIG_FIVE),
        CheckConstraint("year_of_study >= 1", name="year_of_study_positive"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    display_name: Mapped[str] = mapped_column(Text)
    # Private object-storage keys, served only through signed URLs; never public URLs.
    photo_key: Mapped[str | None] = mapped_column(Text)
    photo_blur_key: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)  # written by Kin, editable

    # Big Five from the Mini-IPIP, scored in plain code, never by the LLM.
    big5_o: Mapped[int | None] = mapped_column(SmallInteger)  # openness
    big5_c: Mapped[int | None] = mapped_column(SmallInteger)  # conscientiousness
    big5_e: Mapped[int | None] = mapped_column(SmallInteger)  # extraversion
    big5_a: Mapped[int | None] = mapped_column(SmallInteger)  # agreeableness
    big5_n: Mapped[int | None] = mapped_column(SmallInteger)  # neuroticism

    department: Mapped[str | None] = mapped_column(Text)
    year_of_study: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
