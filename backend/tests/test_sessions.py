"""Refresh-token rotation, reuse detection, revocation and access tokens (day 9)."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.tokens import (
    ACCESS_TOKEN_TTL,
    AUDIENCE,
    ISSUER,
    InvalidAccessTokenError,
    issue_access_token,
    read_access_token,
)
from app.models import AuthSession, User, UserStatus
from app.services import sessions
from app.services.sessions import InvalidRefreshTokenError, RefreshFailure
from tests.conftest import TEST_JWT_SECRET
from tests.test_models import make_user

T0 = datetime(2026, 12, 18, 10, 0, tzinfo=UTC)
SECRET = SecretStr(TEST_JWT_SECRET)


@pytest.fixture
def user(db_session: Session) -> User:
    return make_user(db_session)


def rows(session: Session, user: User) -> list[AuthSession]:
    return list(
        session.scalars(
            select(AuthSession)
            .where(AuthSession.user_id == user.id)
            .order_by(AuthSession.created_at)
        )
    )


def rotate_fails(session: Session, settings: Settings, token: str, now: datetime) -> RefreshFailure:
    with pytest.raises(InvalidRefreshTokenError) as exc:
        sessions.rotate(session, settings, token, now=now)
    return exc.value.reason


# --- refresh tokens -----------------------------------------------------------------


def test_refresh_token_is_stored_only_as_a_hash(
    db_session: Session, settings: Settings, user: User
) -> None:
    pair = sessions.start_session(db_session, settings, user, "Pixel 6a", "203.0.113.57", now=T0)
    (row,) = rows(db_session, user)
    assert pair.refresh_token.encode() not in row.refresh_hash
    assert len(row.refresh_hash) == 32
    assert len(pair.refresh_token) >= 43  # 256 bits, URL-safe base64
    assert row.expires_at == T0 + timedelta(days=30)
    assert row.device_label == "Pixel 6a"
    assert str(row.ip_prefix) == "203.0.113.0/24"  # the network, never the address


def test_refresh_rotates_the_token(db_session: Session, settings: Settings, user: User) -> None:
    first = sessions.start_session(db_session, settings, user, "Pixel 6a", now=T0)
    later = T0 + timedelta(hours=1)
    second = sessions.rotate(db_session, settings, first.refresh_token, now=later)
    assert second.refresh_token != first.refresh_token
    assert second.access_token != first.access_token
    old, new = rows(db_session, user)
    assert old.family_id == new.family_id  # same sign-in
    assert old.revoked_at == later and old.last_used_at == later
    assert new.revoked_at is None and new.device_label == "Pixel 6a"
    assert new.expires_at == later + timedelta(days=30)
    # And the new one rotates again.
    sessions.rotate(db_session, settings, second.refresh_token, now=later)


def test_old_refresh_token_is_rejected_and_revokes_the_sign_in(
    db_session: Session, settings: Settings, user: User
) -> None:
    # The tracker's "done when": an old refresh token is rejected after rotation.
    first = sessions.start_session(db_session, settings, user, now=T0)
    second = sessions.rotate(db_session, settings, first.refresh_token, now=T0)
    assert rotate_fails(db_session, settings, first.refresh_token, T0) is RefreshFailure.REUSED
    # Reuse means the token was copied: the newest token is revoked too, so whoever holds
    # it (the thief or the student) must sign in again.
    assert rotate_fails(db_session, settings, second.refresh_token, T0) is RefreshFailure.REUSED
    assert all(r.revoked_at is not None for r in rows(db_session, user))
    family = rows(db_session, user)[0].family_id
    assert not sessions.family_is_live(db_session, user.id, family, now=T0)


def test_reuse_does_not_touch_the_users_other_devices(
    db_session: Session, settings: Settings, user: User
) -> None:
    phone = sessions.start_session(db_session, settings, user, "phone", now=T0)
    tablet = sessions.start_session(db_session, settings, user, "tablet", now=T0)
    sessions.rotate(db_session, settings, phone.refresh_token, now=T0)
    rotate_fails(db_session, settings, phone.refresh_token, T0)
    sessions.rotate(db_session, settings, tablet.refresh_token, now=T0)


def test_expired_refresh_token_is_rejected(
    db_session: Session, settings: Settings, user: User
) -> None:
    pair = sessions.start_session(db_session, settings, user, now=T0)
    expiry = T0 + timedelta(days=30)
    assert rotate_fails(db_session, settings, pair.refresh_token, expiry) is RefreshFailure.EXPIRED


def test_refresh_token_works_just_before_expiry(
    db_session: Session, settings: Settings, user: User
) -> None:
    pair = sessions.start_session(db_session, settings, user, now=T0)
    almost = T0 + timedelta(days=30) - timedelta(seconds=1)
    sessions.rotate(db_session, settings, pair.refresh_token, now=almost)


@pytest.mark.parametrize("token", ["", "not-a-token", "x" * 43])
def test_unknown_refresh_token_is_rejected(
    db_session: Session, settings: Settings, user: User, token: str
) -> None:
    sessions.start_session(db_session, settings, user, now=T0)
    assert rotate_fails(db_session, settings, token, T0) is RefreshFailure.UNKNOWN


def test_suspended_user_cannot_refresh(db_session: Session, settings: Settings, user: User) -> None:
    pair = sessions.start_session(db_session, settings, user, now=T0)
    user.status = UserStatus.SUSPENDED
    db_session.flush()
    reason = rotate_fails(db_session, settings, pair.refresh_token, T0)
    assert reason is RefreshFailure.INACTIVE_USER
    assert all(r.revoked_at is not None for r in rows(db_session, user))


def test_logout_revokes_one_sign_in_only(
    db_session: Session, settings: Settings, user: User
) -> None:
    phone = sessions.start_session(db_session, settings, user, "phone", now=T0)
    sessions.start_session(db_session, settings, user, "tablet", now=T0)
    phone_family, tablet_family = (r.family_id for r in rows(db_session, user))
    sessions.revoke_family(db_session, phone_family, now=T0)
    assert not sessions.family_is_live(db_session, user.id, phone_family, now=T0)
    assert sessions.family_is_live(db_session, user.id, tablet_family, now=T0)
    assert rotate_fails(db_session, settings, phone.refresh_token, T0) is RefreshFailure.REUSED


def test_a_sign_in_is_only_live_for_its_own_user(
    db_session: Session, settings: Settings, user: User
) -> None:
    # The "other user" case: Rafi's sign-in must not count as Nadia's.
    nadia = make_user(db_session, email="nadia@student.example.edu")
    sessions.start_session(db_session, settings, user, now=T0)
    (row,) = rows(db_session, user)
    assert sessions.family_is_live(db_session, user.id, row.family_id, now=T0)
    assert not sessions.family_is_live(db_session, nadia.id, row.family_id, now=T0)


@pytest.mark.parametrize(
    ("host", "prefix"),
    [
        ("203.0.113.57", "203.0.113.0/24"),
        ("2001:db8:abcd:12::1", "2001:db8:abcd::/48"),
        ("testclient", None),
        (None, None),
    ],
)
def test_ip_prefix(host: str | None, prefix: str | None) -> None:
    assert sessions.ip_prefix(host) == prefix


# --- access tokens ------------------------------------------------------------------


def test_access_token_round_trip() -> None:
    uid, fid = uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    claims = read_access_token(SECRET, issue_access_token(SECRET, uid, fid, now))
    assert (claims.user_id, claims.family_id) == (uid, fid)


def test_access_token_expires_after_15_minutes() -> None:
    issued = datetime.now(UTC) - ACCESS_TOKEN_TTL - timedelta(seconds=1)
    token = issue_access_token(SECRET, uuid.uuid4(), uuid.uuid4(), issued)
    with pytest.raises(InvalidAccessTokenError):
        read_access_token(SECRET, token)


def _forge(claims: dict[str, object], key: str = TEST_JWT_SECRET, alg: str = "HS256") -> str:
    return jwt.encode(claims, key, algorithm=alg)


def _claims(**overrides: object) -> dict[str, object]:
    now = datetime.now(UTC)
    base: dict[str, object] = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": str(uuid.uuid4()),
        "sid": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    base.update(overrides)
    return {k: v for k, v in base.items() if v is not None}


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(_forge(_claims(), key="another-secret-another-secret-0000"), id="wrong-key"),
        pytest.param(_forge(_claims(aud="someone-else")), id="wrong-audience"),
        pytest.param(_forge(_claims(iss="someone-else")), id="wrong-issuer"),
        pytest.param(_forge(_claims(sid=None)), id="no-session"),
        pytest.param(_forge(_claims(sub="not-a-uuid")), id="bad-subject"),
        pytest.param(_forge(_claims(exp=None)), id="no-expiry"),
        pytest.param(_forge(_claims(), key="", alg="none"), id="alg-none"),
        pytest.param("not.a.jwt", id="garbage"),
    ],
)
def test_bad_access_tokens_are_rejected(token: str) -> None:
    with pytest.raises(InvalidAccessTokenError):
        read_access_token(SECRET, token)


def test_tampered_access_token_is_rejected() -> None:
    token = issue_access_token(SECRET, uuid.uuid4(), uuid.uuid4(), datetime.now(UTC))
    header, payload, sig = token.split(".")
    flipped = sig[:-2] + ("A" if sig[-2] != "A" else "B") + sig[-1]
    with pytest.raises(InvalidAccessTokenError):
        read_access_token(SECRET, f"{header}.{payload}.{flipped}")
