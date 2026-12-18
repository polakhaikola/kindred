"""SQLAlchemy models. Import every model here so Alembic sees it in Base.metadata."""

from app.models.access import RolePermission
from app.models.auth import AuthSession, EmailVerification
from app.models.base import Base
from app.models.chat import Conversation, ConversationKind, ConversationMember, Message, MessageKind
from app.models.consent import Consent, ConsentPurpose
from app.models.courses import Course, Enrollment, ScheduleSlot, SlotKind
from app.models.data_requests import DataRequest, DataRequestKind, DataRequestStatus
from app.models.dating import DatingProfile
from app.models.groups import (
    AnswerVisibility,
    DailyAnswer,
    DailyQuestion,
    Group,
    GroupFormedBy,
    GroupMember,
    GroupRole,
)
from app.models.keys import UserKey
from app.models.matching import (
    Connection,
    ConnectionStatus,
    FeedbackEvent,
    FeedbackType,
    MatchAction,
    MatchActionKind,
    MatchSuggestion,
    Mode,
    ScoringConfig,
    UserMode,
)
from app.models.moderation import (
    AuditLog,
    BannedIdentity,
    Block,
    ModerationAction,
    ModerationActionKind,
    ModeratorScope,
    Report,
    ReportEvidence,
    ReportPriority,
    ReportReason,
    ReportStatus,
)
from app.models.onboarding import OnboardingSession
from app.models.profile import Profile
from app.models.tags import ProfileTag, Tag, TagCategory, TagSource
from app.models.university import University
from app.models.user import Role, User, UserStatus

__all__ = [
    "AnswerVisibility",
    "AuditLog",
    "AuthSession",
    "BannedIdentity",
    "Base",
    "Block",
    "Connection",
    "ConnectionStatus",
    "Consent",
    "ConsentPurpose",
    "Conversation",
    "ConversationKind",
    "ConversationMember",
    "Course",
    "DailyAnswer",
    "DailyQuestion",
    "DataRequest",
    "DataRequestKind",
    "DataRequestStatus",
    "DatingProfile",
    "EmailVerification",
    "Enrollment",
    "FeedbackEvent",
    "FeedbackType",
    "Group",
    "GroupFormedBy",
    "GroupMember",
    "GroupRole",
    "MatchAction",
    "MatchActionKind",
    "MatchSuggestion",
    "Message",
    "MessageKind",
    "Mode",
    "ModerationAction",
    "ModerationActionKind",
    "ModeratorScope",
    "OnboardingSession",
    "Profile",
    "ProfileTag",
    "Report",
    "ReportEvidence",
    "ReportPriority",
    "ReportReason",
    "ReportStatus",
    "Role",
    "RolePermission",
    "ScheduleSlot",
    "ScoringConfig",
    "SlotKind",
    "Tag",
    "TagCategory",
    "TagSource",
    "University",
    "User",
    "UserKey",
    "UserMode",
    "UserStatus",
]
