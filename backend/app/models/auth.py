import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, LargeBinary, SmallInteger, Text, text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk


class EmailVerification(Base):
    """A one-time sign-in code sent to a university email (CLAUDE.md rule 5).

    Holds no email and no code: only keyed hashes (HMAC-SHA256 with AUTH_HMAC_KEY), so
    neither a database dump nor a log line reveals them. Not linked to users: the code
    is requested before the account exists. A code expires after 10 minutes, allows
    5 tries and works once.
    """

    __tablename__ = "email_verifications"
    __table_args__ = (
        CheckConstraint("attempts >= 0", name="attempts_not_negative"),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
    )

    id: Mapped[UUIDPk]
    # Looked up on every request and verify.
    email_hash: Mapped[bytes] = mapped_column(LargeBinary, index=True)
    code_hash: Mapped[bytes] = mapped_column(LargeBinary)
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    created_at: Mapped[CreatedAt]
    expires_at: Mapped[datetime]
    # Set when the code is used, or replaced by a newer one; it never works again.
    consumed_at: Mapped[datetime | None]


class AuthSession(Base):
    """One refresh token. Every token from one sign-in shares a family_id (security plan).

    Refreshing revokes this row and adds a new one in the same family (rotation). A
    revoked token that comes back means it was copied: the whole family is revoked.
    Holds only a keyed hash of the token. Named AuthSession so it is never confused with
    SQLAlchemy's Session.
    """

    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        CheckConstraint("char_length(device_label) <= 64", name="device_label_short"),
    )

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Checked on every API request: "does this family still have a live token?"
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    refresh_hash: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    # For the future Devices screen, e.g. "Pixel 6a". Sent by the app, optional.
    device_label: Mapped[str | None] = mapped_column(Text)
    # Network prefix only (/24 or /48), never the full address.
    ip_prefix: Mapped[str | None] = mapped_column(INET)
    created_at: Mapped[CreatedAt]
    last_used_at: Mapped[datetime | None]
    expires_at: Mapped[datetime]
    # Set on rotation, logout, reuse or suspension; the token never works again.
    revoked_at: Mapped[datetime | None]
