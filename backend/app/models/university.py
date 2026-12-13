from sqlalchemy import CheckConstraint, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk


class University(Base):
    """A university whose students may sign up. Its email domain is the sign-in allowlist."""

    __tablename__ = "universities"
    __table_args__ = (
        # Stored lower-case so the allowlist check is a plain equality (day 8).
        CheckConstraint("email_domain = lower(email_domain)", name="email_domain_lowercase"),
    )

    id: Mapped[UUIDPk]
    name: Mapped[str] = mapped_column(Text)
    # The exact domain after "@", e.g. "student.aiub.edu". Subdomains are not implied.
    email_domain: Mapped[str] = mapped_column(Text, unique=True)
    city: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[CreatedAt]
