"""Day 7 schema rules: indexes, privacy constraints and what happens on account deletion."""

import re

import pytest
from sqlalchemy import Engine, LargeBinary, select, text
from sqlalchemy.orm import Session

from app.models import (
    Base,
    Block,
    Connection,
    Conversation,
    ConversationKind,
    ConversationMember,
    DataRequest,
    DataRequestKind,
    DatingProfile,
    FeedbackEvent,
    FeedbackType,
    Group,
    GroupFormedBy,
    Message,
    MessageKind,
    Mode,
    Report,
    ReportEvidence,
    ReportReason,
    ScoringConfig,
    User,
    UserKey,
    UserMode,
)
from tests.test_models import assert_rejected, make_user

# --- indexes ------------------------------------------------------------------------


def test_every_foreign_key_has_an_index(db_engine: Engine) -> None:
    # An index whose leading columns are the foreign key's columns (a primary key or a
    # unique constraint counts). Without one, deleting a user scans every child table.
    sql = text(
        """
        SELECT c.conrelid::regclass::text AS tbl, c.conname
        FROM pg_constraint c
        WHERE c.contype = 'f'
          AND c.connamespace = 'public'::regnamespace
          AND NOT EXISTS (
              SELECT 1 FROM pg_index i
              WHERE i.indrelid = c.conrelid
                AND (i.indkey::int2[])[0:cardinality(c.conkey) - 1] = c.conkey
          )
        ORDER BY 1, 2
        """
    )
    with db_engine.connect() as conn:
        missing = [f"{r.tbl}.{r.conname}" for r in conn.execute(sql)]
    assert missing == []


# --- privacy rules in the schema ----------------------------------------------------

NEVER_COLLECTED = re.compile(r"phone|mobile|gps|latitude|longitude|location|\bnid\b|national")
DATING_TERMS = re.compile(r"dating|orientation|gender|sexual|seeking")


@pytest.mark.parametrize("table", sorted(Base.metadata.tables))
def test_no_phone_gps_or_nid_in_any_table(table: str) -> None:
    # CLAUDE.md rule 2.
    columns = Base.metadata.tables[table].columns.keys()
    assert [c for c in columns if NEVER_COLLECTED.search(c)] == []


@pytest.mark.parametrize("table", sorted(set(Base.metadata.tables) - {"dating_profiles"}))
def test_dating_fields_only_in_dating_profiles(table: str) -> None:
    # CLAUDE.md rule 1.
    columns = Base.metadata.tables[table].columns.keys()
    assert [c for c in columns if DATING_TERMS.search(c)] == []


@pytest.mark.parametrize(
    ("table", "column"),
    [
        ("dating_profiles", "prefs_ciphertext"),
        ("messages", "body_ciphertext"),
        ("report_evidence", "snapshot_ciphertext"),
    ],
)
def test_sensitive_content_is_stored_as_ciphertext(table: str, column: str) -> None:
    # CLAUDE.md rule 6: Tier 3 content is bytes encrypted by the app, with a key version,
    # and there is no plain-text twin column next to it.
    t = Base.metadata.tables[table]
    assert isinstance(t.c[column].type, LargeBinary)
    assert "key_version" in t.c
    assert not {"body", "prefs", "preferences", "snapshot"} & set(t.c.keys())


def test_user_modes_cannot_hold_dating_preferences(db_session: Session) -> None:
    user = make_user(db_session)
    assert_rejected(
        db_session,
        UserMode(user_id=user.id, mode=Mode.DATING, enabled=True, preferences={"seeking": "x"}),
    )


def test_user_modes_dating_switch_and_other_preferences_are_allowed(db_session: Session) -> None:
    user = make_user(db_session)
    db_session.add(UserMode(user_id=user.id, mode=Mode.DATING, enabled=True))
    db_session.add(UserMode(user_id=user.id, mode=Mode.STUDY, preferences={"group_size": 4}))
    db_session.flush()
    dating = db_session.get(UserMode, (user.id, Mode.DATING))
    assert dating is not None
    db_session.refresh(dating)
    assert dating.preferences == {}


def test_dating_modes_default_off(db_session: Session) -> None:
    user = make_user(db_session)
    mode = UserMode(user_id=user.id, mode=Mode.DATING)
    db_session.add(mode)
    db_session.flush()
    db_session.refresh(mode)
    assert mode.enabled is False


def test_groups_cannot_be_dating_groups(db_session: Session) -> None:
    assert_rejected(
        db_session,
        Group(mode=Mode.DATING, name="x", max_size=4, formed_by=GroupFormedBy.MATCHER),
    )


@pytest.mark.parametrize("size", [2, 6])
def test_group_size_is_3_to_5(db_session: Session, size: int) -> None:
    assert_rejected(
        db_session,
        Group(mode=Mode.STUDY, name="x", max_size=size, formed_by=GroupFormedBy.USER),
    )


# --- matching and chat constraints --------------------------------------------------


def _pair(session: Session) -> tuple[User, User]:
    a = make_user(session, "a@student.example.edu")
    b = make_user(session, "b@student.example.edu")
    return (a, b) if a.id < b.id else (b, a)


def test_connection_pair_must_be_ordered(db_session: Session) -> None:
    low, high = _pair(db_session)
    assert_rejected(db_session, Connection(user_a=high.id, user_b=low.id, mode=Mode.FRIENDS))


def test_connection_is_stored_once_per_pair(db_session: Session) -> None:
    low, high = _pair(db_session)
    db_session.add(Connection(user_a=low.id, user_b=high.id, mode=Mode.FRIENDS))
    db_session.flush()
    assert_rejected(db_session, Connection(user_a=low.id, user_b=high.id, mode=Mode.FRIENDS))


def test_one_active_scoring_config_per_mode(db_session: Session) -> None:
    db_session.add(
        ScoringConfig(
            mode=Mode.FRIENDS, version="v1", weights={}, exploration_rate=0.1, active=True
        )
    )
    db_session.flush()
    assert_rejected(
        db_session,
        ScoringConfig(
            mode=Mode.FRIENDS, version="v2", weights={}, exploration_rate=0.1, active=True
        ),
    )


@pytest.mark.parametrize(
    ("kind", "value", "ok"),
    [
        (FeedbackType.CLICK_RATING, 5, True),
        (FeedbackType.CLICK_RATING, 6, False),
        (FeedbackType.CLICK_RATING, None, False),
        (FeedbackType.REPLIED, None, True),
        (FeedbackType.REPLIED, 3, False),
    ],
)
def test_feedback_value_matches_type(
    db_session: Session, kind: FeedbackType, value: int | None, ok: bool
) -> None:
    user = make_user(db_session)
    event = FeedbackEvent(user_id=user.id, type=kind, value=value)
    if ok:
        db_session.add(event)
        db_session.flush()
    else:
        assert_rejected(db_session, event)


def _direct_chat(session: Session) -> tuple[User, User, Conversation]:
    low, high = _pair(session)
    conn = Connection(user_a=low.id, user_b=high.id, mode=Mode.FRIENDS)
    session.add(conn)
    session.flush()
    chat = Conversation(kind=ConversationKind.DIRECT, connection_id=conn.id)
    session.add(chat)
    session.flush()
    session.add_all(
        [
            ConversationMember(conversation_id=chat.id, user_id=low.id),
            ConversationMember(conversation_id=chat.id, user_id=high.id),
        ]
    )
    session.flush()
    return low, high, chat


def test_direct_conversation_needs_a_connection(db_session: Session) -> None:
    assert_rejected(db_session, Conversation(kind=ConversationKind.DIRECT))


@pytest.mark.parametrize(
    ("kind", "has_sender"),
    [(MessageKind.TEXT, False), (MessageKind.ICEBREAKER, True)],
)
def test_message_sender_matches_kind(
    db_session: Session, kind: MessageKind, has_sender: bool
) -> None:
    low, _, chat = _direct_chat(db_session)
    msg = Message(
        conversation_id=chat.id,
        sender_id=low.id if has_sender else None,
        kind=kind,
        body_ciphertext=b"\x00",
        key_version=1,
    )
    assert_rejected(db_session, msg)


def test_destroyed_key_has_no_wrapped_dek(db_session: Session) -> None:
    user = make_user(db_session)
    assert_rejected(db_session, UserKey(user_id=user.id, version=1, wrapped_dek=None, kek_id="k"))


# --- account deletion ---------------------------------------------------------------


def test_deleting_a_user_removes_their_data_and_keeps_safety_records(db_session: Session) -> None:
    gone, other, chat = _direct_chat(db_session)
    db_session.add_all(
        [
            UserMode(user_id=gone.id, mode=Mode.DATING, enabled=True),
            DatingProfile(
                user_id=gone.id, prefs_ciphertext=b"\x01", match_bucket=b"\x02", key_version=1
            ),
            UserKey(user_id=gone.id, version=1, wrapped_dek=b"\x03", kek_id="kms-key-1"),
            Block(blocker_id=gone.id, blocked_id=other.id),
            DataRequest(user_id=gone.id, kind=DataRequestKind.DELETE),
        ]
    )
    msg = Message(
        conversation_id=chat.id,
        sender_id=gone.id,
        kind=MessageKind.TEXT,
        body_ciphertext=b"\x04",
        key_version=1,
    )
    db_session.add(msg)
    db_session.flush()
    report = Report(
        reporter_id=other.id,
        target_user_id=gone.id,
        message_id=msg.id,
        reason=ReportReason.HARASSMENT,
    )
    db_session.add(report)
    db_session.flush()
    db_session.add(ReportEvidence(report_id=report.id, snapshot_ciphertext=b"\x05", key_version=1))
    db_session.flush()

    db_session.delete(gone)
    db_session.flush()
    db_session.expunge_all()

    # Their own data is gone: dating data, keys (crypto-shredding), modes, blocks,
    # and the direct chat with its messages.
    assert db_session.get(DatingProfile, gone.id) is None
    assert db_session.scalars(select(UserKey).where(UserKey.user_id == gone.id)).all() == []
    assert db_session.scalars(select(UserMode).where(UserMode.user_id == gone.id)).all() == []
    assert db_session.scalars(select(Block).where(Block.blocker_id == gone.id)).all() == []
    assert db_session.get(Conversation, chat.id) is None
    assert db_session.get(Message, msg.id) is None

    # The report and its frozen evidence stay, but no longer point at the account.
    kept = db_session.get(Report, report.id)
    assert kept is not None
    assert (kept.reporter_id, kept.target_user_id, kept.message_id) == (other.id, None, None)
    evidence = db_session.scalars(
        select(ReportEvidence).where(ReportEvidence.report_id == report.id)
    ).all()
    assert len(evidence) == 1

    # The deletion request stays as proof it was handled, without the user link.
    requests = db_session.scalars(select(DataRequest)).all()
    assert [(r.user_id, r.kind) for r in requests] == [(None, DataRequestKind.DELETE)]


def test_deleting_a_user_keeps_the_other_user(db_session: Session) -> None:
    gone, other, _ = _direct_chat(db_session)
    db_session.delete(gone)
    db_session.flush()
    db_session.expunge_all()
    assert db_session.get(User, other.id) is not None
    assert db_session.get(User, gone.id) is None
