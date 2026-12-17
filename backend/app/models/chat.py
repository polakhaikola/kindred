import enum
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Index, LargeBinary, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, pg_enum


class ConversationKind(enum.StrEnum):
    DIRECT = "direct"
    GROUP = "group"


class MessageKind(enum.StrEnum):
    TEXT = "text"  # written by a student
    ICEBREAKER = "icebreaker"  # suggested by Kin
    SYSTEM = "system"  # e.g. "Rafi joined the group"


class Conversation(Base):
    """One chat thread: direct (from a connection) or for a group, never both."""

    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint(
            "(kind = 'direct' AND connection_id IS NOT NULL AND group_id IS NULL)"
            " OR (kind = 'group' AND group_id IS NOT NULL AND connection_id IS NULL)",
            name="kind_matches_parent",
        ),
    )

    id: Mapped[UUIDPk]
    kind: Mapped[ConversationKind] = mapped_column(pg_enum(ConversationKind, "conversation_kind"))
    # Unique, so one chat per connection or group; the unique index also serves the FK.
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("connections.id", ondelete="CASCADE"), unique=True
    )
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"), unique=True
    )
    created_at: Mapped[CreatedAt]


class ConversationMember(Base):
    """Who is in a chat and what they have read. Checked on every message (security plan)."""

    __tablename__ = "conversation_members"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    last_read_at: Mapped[datetime | None]
    muted: Mapped[bool] = mapped_column(server_default=false())


class Message(Base):
    """A chat message. The body is Tier 3: stored only as ciphertext.

    Encrypted in the app with the sender's data key (user_keys) before writing
    (CLAUDE.md rule 6), so deleting the sender's key crypto-shreds their messages.
    Kin's messages have no sender. A sender's messages are deleted with their account.
    """

    __tablename__ = "messages"
    __table_args__ = (
        # Students write text; only Kin and the system send without a sender.
        CheckConstraint("(kind = 'text') = (sender_id IS NOT NULL)", name="sender_matches_kind"),
        # Loading a chat, newest first. Also serves as the index on conversation_id.
        Index("ix_messages_conversation_id_created_at", "conversation_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE")
    )
    sender_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[MessageKind] = mapped_column(pg_enum(MessageKind, "message_kind"))
    body_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    key_version: Mapped[int]
    created_at: Mapped[CreatedAt]
    deleted_at: Mapped[datetime | None]
