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
    SmallInteger,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPk, pg_enum


class Mode(enum.StrEnum):
    FRIENDS = "friends"
    STUDY = "study"
    DATING = "dating"


class MatchActionKind(enum.StrEnum):
    # There is no reject (CLAUDE.md): only "Say hi" or "Maybe later".
    SAY_HI = "say_hi"
    MAYBE_LATER = "maybe_later"


class ConnectionStatus(enum.StrEnum):
    ACTIVE = "active"
    ENDED = "ended"


class FeedbackType(enum.StrEnum):
    SAY_HI = "say_hi"
    REPLIED = "replied"
    CHAT_5_MSGS = "chat_5_msgs"
    MET_UP = "met_up"
    CLICK_RATING = "click_rating"
    TALKED_AFTER_WEEK = "talked_after_week"


def mode_enum() -> SAEnum:
    """The one shared match_mode type, used by every table that has a mode."""
    return pg_enum(Mode, "match_mode")


class UserMode(Base):
    """Which modes a student has switched on. Dating is off until switched on.

    Dating preferences (gender sought, orientation) never go here: they live encrypted
    in dating_profiles (CLAUDE.md rule 1). The check constraint enforces it.
    """

    __tablename__ = "user_modes"
    __table_args__ = (
        CheckConstraint(
            "mode <> 'dating' OR preferences = '{}'::jsonb", name="no_dating_preferences"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    mode: Mapped[Mode] = mapped_column(mode_enum(), primary_key=True)
    enabled: Mapped[bool] = mapped_column(server_default=false())
    # e.g. preferred study group size. Never dating filters (see the check above).
    preferences: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class ScoringConfig(Base):
    """Versioned per-mode weights. Retuning adds a row; old suggestions keep their config."""

    __tablename__ = "scoring_configs"
    __table_args__ = (
        UniqueConstraint("mode", "version"),
        CheckConstraint("exploration_rate BETWEEN 0 AND 1", name="exploration_rate_range"),
        # At most one active config per mode.
        Index(
            "uq_scoring_configs_active_mode", "mode", unique=True, postgresql_where=text("active")
        ),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    mode: Mapped[Mode] = mapped_column(mode_enum())
    version: Mapped[str] = mapped_column(Text)
    # {embedding, tags, schedule, traits, courses}
    weights: Mapped[dict[str, Any]] = mapped_column(JSONB)
    exploration_rate: Mapped[float]  # share of random picks; the plan uses 0.10 to 0.20
    active: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[CreatedAt]


class MatchSuggestion(Base):
    """One card shown on Discover, with its score explained."""

    __tablename__ = "match_suggestions"
    __table_args__ = (
        CheckConstraint("user_id <> candidate_id", name="not_self"),
        # The viewer's feed, newest first. Also serves as the index on user_id.
        Index("ix_match_suggestions_user_id_shown_at", "user_id", "shown_at"),
    )

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    mode: Mapped[Mode] = mapped_column(mode_enum())
    score: Mapped[float]
    score_parts: Mapped[dict[str, Any]] = mapped_column(JSONB)  # per-feature contribution
    reasons: Mapped[list[str]] = mapped_column(ARRAY(Text))  # "why you match" lines
    is_exploration: Mapped[bool] = mapped_column(server_default=false())
    config_id: Mapped[int] = mapped_column(
        ForeignKey("scoring_configs.id", ondelete="RESTRICT"), index=True
    )
    shown_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime | None]


class MatchAction(Base):
    """What the viewer tapped on a suggestion."""

    __tablename__ = "match_actions"

    id: Mapped[UUIDPk]
    suggestion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("match_suggestions.id", ondelete="CASCADE"), index=True
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    action: Mapped[MatchActionKind] = mapped_column(pg_enum(MatchActionKind, "match_action"))
    created_at: Mapped[CreatedAt]


class Connection(Base):
    """Created when both people say hi. Unblurs photos and opens a direct chat.

    Stored once per pair, with user_a < user_b, so (A, B) and (B, A) cannot both exist.
    """

    __tablename__ = "connections"
    __table_args__ = (
        CheckConstraint("user_a < user_b", name="ordered_pair"),
        # Leading column user_a: also the index for that foreign key.
        UniqueConstraint("user_a", "user_b", "mode"),
    )

    id: Mapped[UUIDPk]
    user_a: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user_b: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    mode: Mapped[Mode] = mapped_column(mode_enum())
    status: Mapped[ConnectionStatus] = mapped_column(
        pg_enum(ConnectionStatus, "connection_status"),
        server_default=ConnectionStatus.ACTIVE.value,
    )
    created_at: Mapped[CreatedAt]


class FeedbackEvent(Base):
    """Append-only outcome log: the training set for retuning weights.

    Tier 1. Raw rows are kept 90 days, then aggregated without user IDs (security plan).
    A plain table for the pilot; partition by month in a later migration if it grows.
    """

    __tablename__ = "feedback_events"
    __table_args__ = (
        # A 1 to 5 rating for click_rating, and no value for every other type.
        # "value IS NOT NULL" matters: a CHECK that evaluates to NULL counts as passed.
        CheckConstraint(
            "(type = 'click_rating' AND value IS NOT NULL AND value BETWEEN 1 AND 5)"
            " OR (type <> 'click_rating' AND value IS NULL)",
            name="value_matches_type",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    suggestion_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("match_suggestions.id", ondelete="SET NULL"), index=True
    )
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("connections.id", ondelete="SET NULL"), index=True
    )
    type: Mapped[FeedbackType] = mapped_column(pg_enum(FeedbackType, "feedback_type"))
    value: Mapped[int | None] = mapped_column(SmallInteger)
    # Indexed for the 90-day retention job.
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
