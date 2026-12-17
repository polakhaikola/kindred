from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, pg_enum
from app.models.user import Role


class RolePermission(Base):
    """Role to permission map (RBAC), checked by a FastAPI dependency on each router.

    Object ownership is checked separately on every request; a permission never grants
    access to another student's data on its own.
    """

    __tablename__ = "role_permissions"

    # Same Postgres enum type as users.role.
    role: Mapped[Role] = mapped_column(pg_enum(Role, "user_role"), primary_key=True)
    # e.g. "reports.review", "users.suspend"
    permission: Mapped[str] = mapped_column(Text, primary_key=True)
