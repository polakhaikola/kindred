import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, LargeBinary, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt


class UserKey(Base):
    """A user's data-encryption key (DEK), wrapped by the KMS key (KEK).

    Envelope encryption for Tier 3 fields (CLAUDE.md rule 6). The plain DEK is never
    stored. Destroying it (wrapped_dek set to NULL, destroyed_at set) makes every field
    encrypted with it unreadable, even in backups: crypto-shredding.

    Keyed by (user_id, version), so a DEK can be rotated; ciphertext columns elsewhere
    carry key_version to say which one they used.
    """

    __tablename__ = "user_keys"
    __table_args__ = (
        CheckConstraint(
            "(wrapped_dek IS NULL) = (destroyed_at IS NOT NULL)", name="destroyed_means_no_key"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[int] = mapped_column(primary_key=True)
    wrapped_dek: Mapped[bytes | None] = mapped_column(LargeBinary)
    kek_id: Mapped[str] = mapped_column(Text)  # which KMS key wrapped it
    created_at: Mapped[CreatedAt]
    destroyed_at: Mapped[datetime | None]
