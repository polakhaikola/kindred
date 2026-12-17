from datetime import datetime

from sqlalchemy import CheckConstraint, LargeBinary, SmallInteger, text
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
