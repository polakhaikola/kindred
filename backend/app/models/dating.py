import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, LargeBinary, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt


class DatingProfile(Base):
    """Dating preferences: the most dangerous data in the system (CLAUDE.md rule 1).

    - Lives only here, never in profiles, users or user_modes.preferences.
    - Exists only while dating is on: the row is deleted when dating is turned off.
    - Gender sought and orientation are stored only as ciphertext, encrypted in the app
      with the user's data key (user_keys), so deleting that key crypto-shreds them.
    - Never logged, never sent to the LLM, never shown to moderators.
    """

    __tablename__ = "dating_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    prefs_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    # Keyed hash of a coarse "seeking A, is B" bucket, used only to filter candidates.
    # Indexed because the matcher looks it up.
    match_bucket: Mapped[bytes] = mapped_column(LargeBinary, index=True)
    key_version: Mapped[int]
    hidden_from_department: Mapped[bool] = mapped_column(server_default=false())
    # Only shown to people this user said hi to first.
    incognito: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
