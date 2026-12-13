"""SQLAlchemy models. Import every model here so Alembic sees it in Base.metadata."""

from app.models.base import Base
from app.models.consent import Consent, ConsentPurpose
from app.models.profile import Profile
from app.models.university import University
from app.models.user import Role, User, UserStatus

__all__ = [
    "Base",
    "Consent",
    "ConsentPurpose",
    "Profile",
    "Role",
    "University",
    "User",
    "UserStatus",
]
