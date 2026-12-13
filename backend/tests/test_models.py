import re
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Base, Consent, ConsentPurpose, Profile, Role, University, User, UserStatus

# Fake test data only (CLAUDE.md): example domains, made-up names.
DOMAIN = "student.example.edu"


def make_university(session: Session, domain: str = DOMAIN) -> University:
    uni = University(name="Example University", email_domain=domain, city="Dhaka")
    session.add(uni)
    session.flush()
    return uni


def make_user(session: Session, email: str = "rafi@student.example.edu") -> User:
    uni = session.scalar(select(University).where(University.email_domain == DOMAIN))
    user = User(university_id=(uni or make_university(session)).id, email=email)
    session.add(user)
    session.flush()
    return user


def assert_rejected(session: Session, obj: object) -> None:
    session.add(obj)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


# --- universities ---------------------------------------------------------------------


def test_email_domain_must_be_lowercase(db_session: Session) -> None:
    assert_rejected(db_session, University(name="X", email_domain="Student.Example.EDU"))


def test_email_domain_is_unique(db_session: Session) -> None:
    make_university(db_session)
    assert_rejected(db_session, University(name="Copy", email_domain=DOMAIN))


# --- users ----------------------------------------------------------------------------


def test_user_defaults(db_session: Session) -> None:
    user = make_user(db_session)
    db_session.refresh(user)
    assert isinstance(user.id, uuid.UUID)
    assert user.role is Role.STUDENT
    assert user.status is UserStatus.ACTIVE
    assert user.email_verified_at is None
    assert user.deleted_at is None


def test_email_is_unique_regardless_of_case(db_session: Session) -> None:
    user = make_user(db_session, "rafi@student.example.edu")
    assert_rejected(
        db_session, User(university_id=user.university_id, email="RAFI@Student.Example.edu")
    )


def test_user_needs_an_existing_university(db_session: Session) -> None:
    assert_rejected(db_session, User(university_id=uuid.uuid4(), email="x@student.example.edu"))


# --- profiles -------------------------------------------------------------------------


def test_big_five_skipped_means_null(db_session: Session) -> None:
    user = make_user(db_session)
    profile = Profile(user_id=user.id, display_name="Rafi")
    db_session.add(profile)
    db_session.flush()
    db_session.refresh(profile)
    assert [profile.big5_o, profile.big5_c, profile.big5_e, profile.big5_a, profile.big5_n] == [
        None
    ] * 5


@pytest.mark.parametrize("trait", ["big5_o", "big5_c", "big5_e", "big5_a", "big5_n"])
@pytest.mark.parametrize("score", [0, 3, 21])
def test_big_five_outside_4_to_20_is_rejected(db_session: Session, trait: str, score: int) -> None:
    user = make_user(db_session)
    assert_rejected(db_session, Profile(user_id=user.id, display_name="Rafi", **{trait: score}))


def test_big_five_edges_are_accepted(db_session: Session) -> None:
    user = make_user(db_session)
    db_session.add(
        Profile(
            user_id=user.id,
            display_name="Rafi",
            big5_o=4,
            big5_c=20,
            big5_e=12,
            big5_a=4,
            big5_n=20,
        )
    )
    db_session.flush()


# --- consents -------------------------------------------------------------------------


def test_core_consent_requires_18_plus(db_session: Session) -> None:
    user = make_user(db_session)
    assert_rejected(
        db_session, Consent(user_id=user.id, purpose=ConsentPurpose.CORE, policy_version="v1")
    )


def test_core_consent_with_18_plus_is_accepted(db_session: Session) -> None:
    user = make_user(db_session)
    consent = Consent(
        user_id=user.id, purpose=ConsentPurpose.CORE, policy_version="v1", confirmed_18_plus=True
    )
    db_session.add(consent)
    db_session.flush()
    db_session.refresh(consent)
    assert consent.granted_at is not None
    assert consent.withdrawn_at is None


def test_other_purposes_do_not_need_the_age_flag(db_session: Session) -> None:
    user = make_user(db_session)
    db_session.add(Consent(user_id=user.id, purpose=ConsentPurpose.ANALYTICS, policy_version="v1"))
    db_session.flush()


def test_one_active_consent_per_purpose(db_session: Session) -> None:
    user = make_user(db_session)
    db_session.add(Consent(user_id=user.id, purpose=ConsentPurpose.ANALYTICS, policy_version="v1"))
    db_session.flush()
    assert_rejected(
        db_session, Consent(user_id=user.id, purpose=ConsentPurpose.ANALYTICS, policy_version="v2")
    )


def test_withdrawn_consent_keeps_history_and_allows_a_new_grant(db_session: Session) -> None:
    user = make_user(db_session)
    first = Consent(user_id=user.id, purpose=ConsentPurpose.ANALYTICS, policy_version="v1")
    db_session.add(first)
    db_session.flush()
    db_session.refresh(first)
    first.withdrawn_at = first.granted_at + timedelta(days=1)
    db_session.add(Consent(user_id=user.id, purpose=ConsentPurpose.ANALYTICS, policy_version="v2"))
    db_session.flush()
    rows = db_session.scalars(select(Consent).where(Consent.user_id == user.id)).all()
    assert len(rows) == 2


def test_withdrawal_cannot_predate_grant(db_session: Session) -> None:
    user = make_user(db_session)
    now = datetime.now(UTC)
    assert_rejected(
        db_session,
        Consent(
            user_id=user.id,
            purpose=ConsentPurpose.ANALYTICS,
            policy_version="v1",
            granted_at=now,
            withdrawn_at=now - timedelta(seconds=1),
        ),
    )


# --- deletion and privacy rules -------------------------------------------------------


def test_deleting_a_user_removes_profile_and_consents(db_session: Session) -> None:
    user = make_user(db_session)
    db_session.add(Profile(user_id=user.id, display_name="Rafi"))
    db_session.add(
        Consent(
            user_id=user.id,
            purpose=ConsentPurpose.CORE,
            policy_version="v1",
            confirmed_18_plus=True,
        )
    )
    db_session.flush()
    db_session.delete(user)
    db_session.flush()
    db_session.expunge_all()
    assert db_session.get(Profile, user.id) is None
    assert db_session.scalars(select(Consent).where(Consent.user_id == user.id)).all() == []


FORBIDDEN_COLUMN = re.compile(
    r"phone|mobile|gps|latitude|longitude|location|\bnid\b|national|"
    r"dating|orientation|gender|sexual|birth"
)


@pytest.mark.parametrize("table", ["users", "profiles"])
def test_no_forbidden_personal_data_columns(table: str) -> None:
    # CLAUDE.md rules 1, 2 and 4: no phone, GPS or NID anywhere; no dating or orientation
    # data in users or profiles; age is only a confirmation on consents, not a birth date.
    columns = Base.metadata.tables[table].columns.keys()
    assert [c for c in columns if FORBIDDEN_COLUMN.search(c)] == []
