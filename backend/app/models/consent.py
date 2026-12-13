import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, false, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, pg_enum


class ConsentPurpose(enum.StrEnum):
    CORE = "core"  # using Kindred at all; carries the 18+ confirmation
    LLM_ONBOARDING = "llm_onboarding"  # masked answers sent to the LLM provider abroad
    DATING = "dating"
    ANALYTICS = "analytics"


class Consent(Base):
    """Proof of specific consent per purpose (Bangladesh PDPA 2026).

    Rows are never edited to grant again: withdrawing sets withdrawn_at, and a new
    grant is a new row, so the history of what was agreed to, and when, is kept.
    """

    __tablename__ = "consents"
    __table_args__ = (
        # Pilot is 18+ only (CLAUDE.md rule 4): the core consent must carry the confirmation.
        CheckConstraint("purpose <> 'core' OR confirmed_18_plus", name="core_requires_18_plus"),
        CheckConstraint(
            "withdrawn_at IS NULL OR withdrawn_at >= granted_at", name="withdrawn_after_granted"
        ),
        # At most one active grant per user and purpose.
        Index(
            "uq_consents_active_user_purpose",
            "user_id",
            "purpose",
            unique=True,
            postgresql_where=text("withdrawn_at IS NULL"),
        ),
    )

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    purpose: Mapped[ConsentPurpose] = mapped_column(pg_enum(ConsentPurpose, "consent_purpose"))
    # Version of the privacy notice / consent text the student saw, e.g. "2026-12-v1".
    policy_version: Mapped[str] = mapped_column(Text)
    # The student confirmed they are 18 or older. Only the confirmation, no birth date.
    confirmed_18_plus: Mapped[bool] = mapped_column(server_default=false())
    granted_at: Mapped[datetime] = mapped_column(server_default=func.now())
    withdrawn_at: Mapped[datetime | None]
