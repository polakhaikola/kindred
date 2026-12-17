"""Blocks, reports and what moderators do with them.

When a user is deleted, safety records (reports, evidence, moderation actions, audit
log) are kept for their retention period, but every link to the deleted account is set
to NULL (decision log, 2026-12-13). Blocks belong to the blocker and go with them.
"""

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    Text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, pg_enum


class ReportReason(enum.StrEnum):
    HARASSMENT = "harassment"
    SPAM = "spam"
    FAKE = "fake"
    SAFETY = "safety"
    OTHER = "other"
    # Added by the security plan; image_threat and unsafe jump the queue.
    IMAGE_THREAT = "image_threat"
    UNSAFE = "unsafe"
    UNDERAGE = "underage"


class ReportPriority(enum.StrEnum):
    NORMAL = "normal"
    URGENT = "urgent"  # target: seen within 2 hours during the pilot


class ReportStatus(enum.StrEnum):
    OPEN = "open"
    REVIEWING = "reviewing"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class ModerationActionKind(enum.StrEnum):
    WARN = "warn"
    MUTE = "mute"
    SUSPEND = "suspend"
    BAN = "ban"
    RESTORE = "restore"


class Block(Base):
    """A block: a hard, two-way filter in matching, groups and chat."""

    __tablename__ = "blocks"
    __table_args__ = (CheckConstraint("blocker_id <> blocked_id", name="not_self"),)

    blocker_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    blocked_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    created_at: Mapped[CreatedAt]


class Report(Base):
    """A student flags a person or a message. Kept 2 years after closure."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("reporter_id <> target_user_id", name="not_self"),
        # The moderation queue: open reports, urgent first, oldest first.
        Index("ix_reports_status_priority_created_at", "status", "priority", "created_at"),
    )

    id: Mapped[UUIDPk]
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    # The live message may be deleted; report_evidence keeps a frozen copy.
    message_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("messages.id", ondelete="SET NULL"), index=True
    )
    reason: Mapped[ReportReason] = mapped_column(pg_enum(ReportReason, "report_reason"))
    priority: Mapped[ReportPriority] = mapped_column(
        pg_enum(ReportPriority, "report_priority"), server_default=ReportPriority.NORMAL.value
    )
    status: Mapped[ReportStatus] = mapped_column(
        pg_enum(ReportStatus, "report_status"), server_default=ReportStatus.OPEN.value
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[CreatedAt]
    # Start of the 2-year retention clock.
    closed_at: Mapped[datetime | None]


class ReportEvidence(Base):
    """A frozen, encrypted copy of the reported messages, photo or profile.

    Deleting a message or an account does not destroy the evidence. It is encrypted with
    a service key, not the user's data key, so crypto-shredding a user leaves it readable
    for the report's retention period.
    """

    __tablename__ = "report_evidence"

    id: Mapped[UUIDPk]
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), index=True
    )
    snapshot_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    key_version: Mapped[int]
    captured_at: Mapped[CreatedAt]


class ModerationAction(Base):
    """What a moderator did, and until when (NULL means permanent)."""

    __tablename__ = "moderation_actions"

    id: Mapped[UUIDPk]
    report_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reports.id", ondelete="SET NULL"), index=True
    )
    moderator_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[ModerationActionKind] = mapped_column(
        pg_enum(ModerationActionKind, "moderation_action")
    )
    until: Mapped[datetime | None]
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[CreatedAt]


class AuditLog(Base):
    """Append-only record of every moderator and admin action, tied to a case.

    Written through an insert-only database role (security plan; roles come with
    staging). Never holds message bodies or Tier 3 fields.
    """

    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_entity_entity_id", "entity", "entity_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(Text)  # e.g. "report.view", "user.suspend"
    entity: Mapped[str] = mapped_column(Text)  # e.g. "report", "user"
    entity_id: Mapped[uuid.UUID | None]
    diff: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    report_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reports.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[CreatedAt]


class ModeratorScope(Base):
    """Which universities a moderator may handle. Never their own (security plan)."""

    __tablename__ = "moderator_scopes"

    moderator_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    university_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    can_moderate: Mapped[bool] = mapped_column(server_default=true())


class BannedIdentity(Base):
    """Ban-evasion check without keeping the email: a keyed hash (HMAC) of it."""

    __tablename__ = "banned_identities"

    email_hmac: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    reason: Mapped[str | None] = mapped_column(Text)
    banned_at: Mapped[CreatedAt]
    expires_at: Mapped[datetime | None]
