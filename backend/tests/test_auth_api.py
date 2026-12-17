"""POST /auth/request-code: allowlist, rate limits, failures, and what never leaks."""

import logging
from collections.abc import Iterator

import fakeredis
import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import email_sender
from app.core.config import Settings
from app.core.db import get_session
from app.core.redis import get_redis
from app.main import create_app
from app.models import EmailVerification
from app.services.rate_limit import Limit, RateLimitedError, hit
from tests.test_models import DOMAIN, make_university
from tests.test_otp import FakeSender

URL = "/auth/request-code"
EMAIL = f"rafi@{DOMAIN}"


class FailingSender:
    def send(self, to: str, subject: str, body: str) -> None:
        raise ConnectionRefusedError(f"cannot deliver to {to}")


@pytest.fixture
def sender() -> FakeSender:
    return FakeSender()


@pytest.fixture
def redis() -> Redis:
    return fakeredis.FakeRedis()


@pytest.fixture
def api(
    settings: Settings, db_session: Session, redis: Redis, sender: FakeSender
) -> Iterator[TestClient]:
    make_university(db_session)
    app = create_app(settings)
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[get_redis] = lambda: redis
    app.dependency_overrides[email_sender] = lambda: sender
    with TestClient(app) as client:
        yield client


def codes_in_db(session: Session) -> int:
    return len(session.scalars(select(EmailVerification)).all())


def test_university_email_gets_a_code(
    api: TestClient, sender: FakeSender, db_session: Session
) -> None:
    resp = api.post(URL, json={"email": f"  Rafi@{DOMAIN.upper()}"})
    assert resp.status_code == 202
    assert resp.json() == {
        "status": "sent",
        "expires_in_seconds": 600,
        "resend_after_seconds": 60,
    }
    assert [to for to, _, _ in sender.sent] == [EMAIL]
    # The code goes by email only, never in the API response.
    assert sender.last_code() not in resp.text
    assert codes_in_db(db_session) == 1


@pytest.mark.parametrize("email", ["rafi@gmail.com", f"rafi@sub.{DOMAIN}", "not-an-email"])
def test_non_university_email_is_refused(
    api: TestClient, sender: FakeSender, db_session: Session, email: str
) -> None:
    resp = api.post(URL, json={"email": email})
    assert resp.status_code == 422
    assert resp.json() == {"detail": "not_university_email"}
    assert sender.sent == []
    assert codes_in_db(db_session) == 0


def test_extra_fields_are_refused(api: TestClient) -> None:
    resp = api.post(URL, json={"email": EMAIL, "university_id": "x"})
    assert resp.status_code == 422


def test_second_request_within_a_minute_is_limited(api: TestClient, sender: FakeSender) -> None:
    assert api.post(URL, json={"email": EMAIL}).status_code == 202
    resp = api.post(URL, json={"email": EMAIL.upper()})  # same email, other spelling
    assert resp.status_code == 429
    assert resp.json() == {"detail": "too_many_requests"}
    assert 1 <= int(resp.headers["Retry-After"]) <= 60
    assert len(sender.sent) == 1


def test_limit_for_one_email_does_not_block_another(api: TestClient) -> None:
    assert api.post(URL, json={"email": EMAIL}).status_code == 202
    assert api.post(URL, json={"email": f"nadia@{DOMAIN}"}).status_code == 202


def test_one_ip_is_limited_across_emails(api: TestClient, sender: FakeSender) -> None:
    for i in range(60):
        assert api.post(URL, json={"email": f"s{i}@{DOMAIN}"}).status_code == 202
    resp = api.post(URL, json={"email": f"s60@{DOMAIN}"})
    assert resp.status_code == 429
    assert len(sender.sent) == 60


def test_ip_limit_counts_non_university_attempts(api: TestClient) -> None:
    # Probing with random domains still uses up the IP's allowance.
    for i in range(60):
        api.post(URL, json={"email": f"x{i}@gmail.com"})
    assert api.post(URL, json={"email": EMAIL}).status_code == 429


def test_redis_down_fails_closed(
    settings: Settings, db_session: Session, sender: FakeSender
) -> None:
    make_university(db_session)
    app = create_app(settings)
    dead = Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2)
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[get_redis] = lambda: dead
    app.dependency_overrides[email_sender] = lambda: sender
    with TestClient(app) as client:
        resp = client.post(URL, json={"email": EMAIL})
    assert resp.status_code == 503
    assert sender.sent == []
    assert codes_in_db(db_session) == 0


def test_email_failure_leaves_no_code(
    settings: Settings, db_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    make_university(db_session)
    app = create_app(settings)
    app.dependency_overrides[get_session] = lambda: db_session
    fake = fakeredis.FakeRedis()
    app.dependency_overrides[get_redis] = lambda: fake
    app.dependency_overrides[email_sender] = lambda: FailingSender()
    # create_app replaced the root log handlers; put pytest's capture handler back.
    logging.getLogger().addHandler(caplog.handler)
    with TestClient(app) as client:
        resp = client.post(URL, json={"email": EMAIL})
    assert resp.status_code == 503
    assert codes_in_db(db_session) == 0
    # The SMTP error mentioned the address; the log line must not.
    assert "otp_email_failed" in caplog.text
    assert "rafi" not in caplog.text.lower()


def test_logs_never_contain_the_code_or_email(
    api: TestClient, sender: FakeSender, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    api.post(URL, json={"email": EMAIL})
    api.post(URL, json={"email": EMAIL})  # rate limited
    api.post(URL, json={"email": "rafi@gmail.com"})  # refused
    out = caplog.text
    assert "otp_issued" in out  # logging works, so the checks below mean something
    assert sender.last_code() not in out
    assert "rafi" not in out.lower()


# --- the rate limiter itself -------------------------------------------------------


def test_fixed_window_resets_with_the_next_window() -> None:
    redis = fakeredis.FakeRedis()
    limit = Limit("test-hour", max_hits=5, window_seconds=3600)
    start = 7200.0  # start of a window
    for _ in range(5):
        hit(redis, limit, b"subject", now=start)
    with pytest.raises(RateLimitedError) as exc:
        hit(redis, limit, b"subject", now=start + 600)
    assert exc.value.retry_after == 3000
    hit(redis, limit, b"subject", now=start + 3600)  # next window


def test_keys_hold_no_raw_email_and_expire(api: TestClient, redis: Redis) -> None:
    api.post(URL, json={"email": EMAIL})
    keys = [k.decode() for k in redis.scan_iter("*") if isinstance(k, bytes)]
    assert len(keys) == 3  # IP, email per minute, email per hour
    assert all("rafi" not in k and "127.0.0.1" not in k and "testclient" not in k for k in keys)
    assert all(0 < redis.ttl(k) <= 3600 for k in keys)


def test_rate_limit_on_a_real_redis_server(real_redis: Redis) -> None:
    # The same counting against a real server (CI runs one; skipped locally without).
    limit = Limit("test-real", max_hits=2, window_seconds=60)
    hit(real_redis, limit, b"s", now=600.0)
    hit(real_redis, limit, b"s", now=600.0)
    with pytest.raises(RateLimitedError):
        hit(real_redis, limit, b"s", now=600.0)
    ttls = [real_redis.ttl(k) for k in real_redis.scan_iter("rl:test-real:*")]
    assert ttls and all(0 < t <= 60 for t in ttls)
