"""POST /auth/verify, /auth/refresh, /auth/logout and GET /me (day 9)."""

import logging
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import fakeredis
import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import email_sender
from app.core.config import Settings
from app.core.db import get_session
from app.core.redis import get_redis
from app.core.tokens import AUDIENCE, ISSUER
from app.main import create_app
from app.models import AuthSession, Consent, ConsentPurpose, EmailVerification, User, UserStatus
from app.services import otp
from tests.conftest import TEST_JWT_SECRET
from tests.test_models import DOMAIN, make_university
from tests.test_otp import FakeSender

EMAIL = f"rafi@{DOMAIN}"
REVIEWER = f"store-review@{DOMAIN}"
REVIEWER_CODE = "246810"

MakeApi = Callable[..., TestClient]
Tokens = dict[str, Any]  # a JSON body: token strings and lifetimes in seconds


@pytest.fixture
def sender() -> FakeSender:
    return FakeSender()


@pytest.fixture
def make_api(settings: Settings, db_session: Session, sender: FakeSender) -> Iterator[MakeApi]:
    """An app on the test database with fakeredis; pass settings overrides as keywords."""
    make_university(db_session)
    clients: list[TestClient] = []

    def build(**overrides: object) -> TestClient:
        app = create_app(settings.model_copy(update=overrides))
        redis = fakeredis.FakeRedis()
        app.dependency_overrides[get_session] = lambda: db_session
        app.dependency_overrides[get_redis] = lambda: redis
        app.dependency_overrides[email_sender] = lambda: sender
        client = TestClient(app)
        clients.append(client)
        return client

    yield build
    for c in clients:
        c.close()


@pytest.fixture
def api(make_api: MakeApi) -> TestClient:
    return make_api()


def code_for(api: TestClient, sender: FakeSender, email: str = EMAIL) -> str:
    assert api.post("/auth/request-code", json={"email": email}).status_code == 202
    return sender.last_code()


def sign_in(api: TestClient, sender: FakeSender, email: str = EMAIL, **extra: str) -> Tokens:
    resp = api.post(
        "/auth/verify", json={"email": email, "code": code_for(api, sender, email), **extra}
    )
    assert resp.status_code == 200, resp.text
    tokens: Tokens = resp.json()
    return tokens


def bearer(tokens: Tokens) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def refresh(api: TestClient, tokens: Tokens) -> tuple[int, Tokens]:
    """POST /auth/refresh with these tokens' refresh token: (status code, JSON body)."""
    resp = api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    body: Tokens = resp.json()
    return resp.status_code, body


def sign_in_again(
    api: TestClient, sender: FakeSender, db_session: Session, settings: Settings
) -> Tokens:
    """A second sign-in for EMAIL within the resend cooldown: issue the code directly."""
    otp.issue_code(db_session, settings.auth_hmac_key, sender, EMAIL)
    resp = api.post("/auth/verify", json={"email": EMAIL, "code": sender.last_code()})
    assert resp.status_code == 200, resp.text
    tokens: Tokens = resp.json()
    return tokens


# --- verify ---------------------------------------------------------------------------


def test_verify_signs_up_and_returns_tokens(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    tokens = sign_in(api, sender, device_label="Pixel 6a")
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 900
    assert tokens["refresh_expires_in"] == 30 * 24 * 3600
    user = db_session.scalars(select(User).where(User.email == EMAIL)).one()
    assert user.email_verified_at is not None
    (row,) = db_session.scalars(select(AuthSession).where(AuthSession.user_id == user.id))
    assert row.device_label == "Pixel 6a"
    assert row.ip_prefix is None  # TestClient's "testclient" host is not an IP


def test_second_sign_in_uses_the_same_account(
    api: TestClient, sender: FakeSender, db_session: Session, settings: Settings
) -> None:
    sign_in(api, sender)
    sign_in_again(api, sender, db_session, settings)
    assert len(db_session.scalars(select(User).where(User.email == EMAIL)).all()) == 1
    assert len(db_session.scalars(select(AuthSession)).all()) == 2  # two sign-ins


def test_wrong_code_is_rejected_and_counted(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    code = code_for(api, sender)
    wrong = f"{(int(code) + 1) % 1_000_000:06d}"
    resp = api.post("/auth/verify", json={"email": EMAIL, "code": wrong})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "invalid_code"}
    assert db_session.scalars(select(EmailVerification)).one().attempts == 1
    assert db_session.scalars(select(User)).all() == []


def test_used_code_is_rejected(api: TestClient, sender: FakeSender) -> None:
    code = code_for(api, sender)
    assert api.post("/auth/verify", json={"email": EMAIL, "code": code}).status_code == 200
    resp = api.post("/auth/verify", json={"email": EMAIL, "code": code})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "invalid_code"}


@pytest.mark.parametrize("email", ["rafi@gmail.com", "not-an-email", f"rafi@sub.{DOMAIN}"])
def test_non_university_email_gets_the_same_answer(api: TestClient, email: str) -> None:
    resp = api.post("/auth/verify", json={"email": email, "code": "123456"})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "invalid_code"}


def test_verify_tries_are_limited_per_email(api: TestClient, sender: FakeSender) -> None:
    code_for(api, sender)
    for _ in range(10):
        api.post("/auth/verify", json={"email": EMAIL, "code": "000000"})
    resp = api.post("/auth/verify", json={"email": EMAIL, "code": "000000"})
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers


def test_verify_fails_closed_without_redis(
    settings: Settings, db_session: Session, sender: FakeSender
) -> None:
    make_university(db_session)
    app = create_app(settings)
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[get_redis] = lambda: Redis(
        host="127.0.0.1", port=1, socket_connect_timeout=0.2
    )
    with TestClient(app) as client:
        resp = client.post("/auth/verify", json={"email": EMAIL, "code": "123456"})
    assert resp.status_code == 503


def test_suspended_account_cannot_sign_in(
    api: TestClient, sender: FakeSender, db_session: Session, settings: Settings
) -> None:
    sign_in(api, sender)
    db_session.scalars(select(User)).one().status = UserStatus.SUSPENDED
    db_session.flush()
    otp.issue_code(db_session, settings.auth_hmac_key, sender, EMAIL)
    resp = api.post("/auth/verify", json={"email": EMAIL, "code": sender.last_code()})
    assert resp.status_code == 403
    assert resp.json() == {"detail": "account_unavailable"}


def test_extra_fields_are_refused(api: TestClient) -> None:
    resp = api.post("/auth/verify", json={"email": EMAIL, "code": "123456", "role": "admin"})
    assert resp.status_code == 422


# --- GET /me ----------------------------------------------------------------------------


def test_me_returns_the_signed_in_student(api: TestClient, sender: FakeSender) -> None:
    resp = api.get("/me", headers=bearer(sign_in(api, sender)))
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == EMAIL
    assert body["role"] == "student"
    assert body["university"]["name"] == "Example University"
    assert body["consent_required"] is True  # the 18+ consent step is day 13
    assert set(body) == {"id", "email", "role", "university", "created_at", "consent_required"}


def test_me_knows_when_core_consent_is_given(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    tokens = sign_in(api, sender)
    user = db_session.scalars(select(User)).one()
    db_session.add(
        Consent(
            user_id=user.id,
            purpose=ConsentPurpose.CORE,
            policy_version="test-v1",
            confirmed_18_plus=True,
        )
    )
    db_session.flush()
    assert api.get("/me", headers=bearer(tokens)).json()["consent_required"] is False


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer not.a.jwt"},
        {"Authorization": "Basic cmFmaTpwdw=="},
    ],
)
def test_me_needs_a_valid_token(api: TestClient, headers: dict[str, str]) -> None:
    resp = api.get("/me", headers=headers)
    assert resp.status_code == 401
    assert resp.json() == {"detail": "not_authenticated"}
    assert resp.headers["WWW-Authenticate"] == "Bearer"


def test_each_token_sees_only_its_own_account(api: TestClient, sender: FakeSender) -> None:
    # The "other user" case.
    rafi = sign_in(api, sender)
    nadia = sign_in(api, sender, email=f"nadia@{DOMAIN}")
    assert api.get("/me", headers=bearer(rafi)).json()["email"] == EMAIL
    assert api.get("/me", headers=bearer(nadia)).json()["email"] == f"nadia@{DOMAIN}"


def test_token_for_another_users_sign_in_is_refused(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    # Even a correctly signed token cannot pair Nadia's id with Rafi's sign-in.
    sign_in(api, sender)
    sign_in(api, sender, email=f"nadia@{DOMAIN}")
    rafi_row = db_session.scalars(select(AuthSession).join(User).where(User.email == EMAIL)).one()
    nadia_id = db_session.scalars(select(User.id).where(User.email == f"nadia@{DOMAIN}")).one()
    now = datetime.now(UTC)
    forged = jwt.encode(
        {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": str(nadia_id),
            "sid": str(rafi_row.family_id),
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    assert api.get("/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_suspension_works_at_once(api: TestClient, sender: FakeSender, db_session: Session) -> None:
    tokens = sign_in(api, sender)
    db_session.scalars(select(User)).one().status = UserStatus.SUSPENDED
    db_session.flush()
    assert api.get("/me", headers=bearer(tokens)).status_code == 401
    assert refresh(api, tokens)[0] == 401


# --- refresh --------------------------------------------------------------------------


def test_refresh_rotates_and_the_old_token_is_rejected(api: TestClient, sender: FakeSender) -> None:
    # The tracker's "done when", end to end.
    first = sign_in(api, sender)
    status, second = refresh(api, first)
    assert status == 200
    assert second["refresh_token"] != first["refresh_token"]
    assert api.get("/me", headers=bearer(second)).status_code == 200
    # The old access token still works until it expires: both belong to the same sign-in.
    assert api.get("/me", headers=bearer(first)).status_code == 200

    assert refresh(api, first) == (401, {"detail": "invalid_refresh_token"})
    # Reuse revoked the whole sign-in: the newest tokens are dead too.
    assert refresh(api, second)[0] == 401
    assert api.get("/me", headers=bearer(second)).status_code == 401


def test_unknown_refresh_token_is_rejected(api: TestClient) -> None:
    resp = api.post("/auth/refresh", json={"refresh_token": "made-up"})
    assert resp.status_code == 401
    assert resp.headers["WWW-Authenticate"] == "Bearer"


def test_access_token_is_not_a_refresh_token(api: TestClient, sender: FakeSender) -> None:
    tokens = sign_in(api, sender)
    resp = api.post("/auth/refresh", json={"refresh_token": tokens["access_token"][:128]})
    assert resp.status_code in (401, 422)


# --- logout ---------------------------------------------------------------------------


def test_logout_revokes_this_device_only(
    api: TestClient, sender: FakeSender, db_session: Session, settings: Settings
) -> None:
    phone = sign_in(api, sender)
    tablet = sign_in_again(api, sender, db_session, settings)

    assert api.post("/auth/logout", headers=bearer(phone)).status_code == 204
    assert api.get("/me", headers=bearer(phone)).status_code == 401  # at once
    assert refresh(api, phone)[0] == 401
    assert api.get("/me", headers=bearer(tablet)).status_code == 200
    assert refresh(api, tablet)[0] == 200


def test_logout_needs_a_token(api: TestClient) -> None:
    assert api.post("/auth/logout").status_code == 401


# --- store-reviewer account -------------------------------------------------------------


def reviewer_api(make_api: MakeApi, enabled: bool = True) -> TestClient:
    return make_api(
        reviewer_login_enabled=enabled,
        reviewer_email=REVIEWER,
        reviewer_code=SecretStr(REVIEWER_CODE),
    )


def test_reviewer_signs_in_with_the_fixed_code(
    make_api: MakeApi, sender: FakeSender, caplog: pytest.LogCaptureFixture
) -> None:
    api = reviewer_api(make_api)
    logging.getLogger().addHandler(caplog.handler)
    assert api.post("/auth/request-code", json={"email": REVIEWER}).status_code == 202
    assert sender.sent == []  # nothing is emailed to the reviewer address
    resp = api.post("/auth/verify", json={"email": REVIEWER.upper(), "code": REVIEWER_CODE})
    assert resp.status_code == 200
    assert api.get("/me", headers=bearer(resp.json())).json()["email"] == REVIEWER
    assert "reviewer_login" in caplog.text


def test_reviewer_code_works_for_no_other_email(make_api: MakeApi, sender: FakeSender) -> None:
    # The tracker's common mistake: a bypass open for any email.
    api = reviewer_api(make_api)
    code_for(api, sender)  # Rafi has a real code pending
    resp = api.post("/auth/verify", json={"email": EMAIL, "code": REVIEWER_CODE})
    assert resp.status_code == 400


def test_reviewer_code_does_nothing_when_the_flag_is_off(make_api: MakeApi) -> None:
    api = reviewer_api(make_api, enabled=False)
    resp = api.post("/auth/verify", json={"email": REVIEWER, "code": REVIEWER_CODE})
    assert resp.status_code == 400


def test_reviewer_wrong_code_is_rejected_and_limited(make_api: MakeApi) -> None:
    api = reviewer_api(make_api)
    for _ in range(10):
        resp = api.post("/auth/verify", json={"email": REVIEWER, "code": "135790"})
        assert resp.status_code == 400
    # A fixed code has no per-code counter, so the per-email limit caps guessing.
    resp = api.post("/auth/verify", json={"email": REVIEWER, "code": REVIEWER_CODE})
    assert resp.status_code == 429


def test_reviewer_email_must_be_on_the_allowlist(make_api: MakeApi) -> None:
    api = make_api(
        reviewer_login_enabled=True,
        reviewer_email="review@gmail.com",
        reviewer_code=SecretStr(REVIEWER_CODE),
    )
    resp = api.post("/auth/verify", json={"email": "review@gmail.com", "code": REVIEWER_CODE})
    assert resp.status_code == 400


# --- what never leaks -----------------------------------------------------------------


def test_tokens_codes_and_emails_never_reach_the_logs(
    api: TestClient, sender: FakeSender, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    logging.getLogger().addHandler(caplog.handler)
    first = sign_in(api, sender)
    code = sender.last_code()
    second = refresh(api, first)[1]
    refresh(api, first)  # reuse
    api.post("/auth/verify", json={"email": EMAIL, "code": "000000"})
    api.post("/auth/logout", headers=bearer(second))
    out = caplog.text
    assert "signed_in" in out and "refresh_token_reuse" in out  # logging works
    for secret in (code, first["access_token"], first["refresh_token"], second["refresh_token"]):
        assert secret not in out
    assert "rafi" not in out.lower()


def test_refresh_tokens_are_stored_only_as_hashes(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    tokens = sign_in(api, sender)
    (row,) = db_session.scalars(select(AuthSession))
    assert tokens["refresh_token"].encode() not in row.refresh_hash
    assert row.user_id is not None and isinstance(row.family_id, uuid.UUID)
