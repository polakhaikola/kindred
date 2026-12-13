import enum
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPk, pg_enum


class DataRequestKind(enum.StrEnum):
    EXPORT = "export"  # right of access
    DELETE = "delete"  # erasure
    CORRECT = "correct"  # correction, answered within 30 days


class DataRequestStatus(enum.StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"


class DataRequest(Base):
    """A data-rights request under the Bangladesh PDPA 2026, tracked against deadlines.

    Kept after the account is deleted (user_id set to NULL) as proof the request was
    handled; it holds no personal data itself.
    """

    __tablename__ = "data_requests"

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[DataRequestKind] = mapped_column(pg_enum(DataRequestKind, "data_request_kind"))
    status: Mapped[DataRequestStatus] = mapped_column(
        pg_enum(DataRequestStatus, "data_request_status"),
        server_default=DataRequestStatus.PENDING.value,
    )
    requested_at: Mapped[datetime] = mapped_column(server_default=func.now())
    completed_at: Mapped[datetime | None]
