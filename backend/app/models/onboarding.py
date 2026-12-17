import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk


class OnboardingSession(Base):
    """One onboarding chat with Kin and the drafts pulled out of it.

    The raw transcript is Tier 2 free text: a purge job deletes it at purge_after
    (30 days after the student confirms the profile). The derived tags and Big Five
    scores are kept on the profile, not here.
    """

    __tablename__ = "onboarding_sessions"

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    transcript: Mapped[list[Any] | None] = mapped_column(JSONB)
    # Draft tags, traits and summary, before the student confirms them.
    extracted: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[CreatedAt]
    completed_at: Mapped[datetime | None]
    purge_after: Mapped[datetime | None] = mapped_column(index=True)
