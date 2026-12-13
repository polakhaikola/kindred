import enum
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, pg_enum


class Role(enum.StrEnum):
    STUDENT = "student"
    MODERATOR = "moderator"
    ADMIN = "admin"


class UserStatus(enum.StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DELETED = "deleted"


class User(Base):
    """The account.

    Privacy (CLAUDE.md): no phone number, GPS or national ID, ever. Dating and orientation
    data never go here; they live in dating_profiles. Age confirmation is on consents.
    """

    __tablename__ = "users"

    id: Mapped[UUIDPk]
    university_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"), index=True
    )
    # citext: unique regardless of case, so Rafi@ and rafi@ cannot be two accounts.
    # The security plan moves this behind a lookup hash later.
    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    email_verified_at: Mapped[datetime | None]
    role: Mapped[Role] = mapped_column(
        pg_enum(Role, "user_role"), server_default=Role.STUDENT.value
    )
    status: Mapped[UserStatus] = mapped_column(
        pg_enum(UserStatus, "user_status"), server_default=UserStatus.ACTIVE.value
    )
    created_at: Mapped[CreatedAt]
    # Soft delete before the purge job removes personal data (security plan).
    deleted_at: Mapped[datetime | None]
