"""One-time code service: allowlist, hashed storage, expiry, single use (day 8)."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EmailVerification
from app.services import otp
from app.services.otp import CheckResult
from tests.conftest import TEST_HMAC_KEY
from tests.test_models import DOMAIN, make_university

KEY = SecretStr(TEST_HMAC_KEY)
EMAIL = f"rafi@{DOMAIN}"
T0 = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)


class FakeSender:
    """Records emails instead of sending them."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        self.sent.append((to, subject, body))

    def last_code(self) -> str:
        match = re.search(r"\b(\d{6})\b", self.sent[-1][2])
        assert match is not None
        return match.group(1)


@pytest.fixture
def uni_session(db_session: Session) -> Session:
    make_university(db_session)
    return db_session


def issue(session: Session, sender: FakeSender, email: str = EMAIL, now: datetime = T0) -> str:
    otp.issue_code(session, KEY, sender, email, now=now)
    return sender.last_code()


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


# --- allowlist ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "email",
    [
        "rafi@gmail.com",
        f"rafi@sub.{DOMAIN}",  # subdomains are not implied
        f"rafi@{DOMAIN}.evil.com",  # lookalike
        f"rafi@{DOMAIN[1:]}",
    ],
)
def test_non_university_email_gets_no_code(uni_session: Session, email: str) -> None:
    sender = FakeSender()
    with pytest.raises(otp.NotUniversityEmailError):
        otp.issue_code(uni_session, KEY, sender, otp.normalize_email(email))
    assert sender.sent == []
    assert uni_session.scalars(select(EmailVerification)).all() == []


@pytest.mark.parametrize("raw", ["", "rafi", "rafi@", "@student.example.edu", "a b@x.edu"])
def test_malformed_email_is_rejected(raw: str) -> None:
    with pytest.raises(otp.NotUniversityEmailError):
        otp.normalize_email(raw)


def test_email_is_normalized_to_lower_case() -> None:
    assert otp.normalize_email(f"  Rafi@{DOMAIN.upper()} ") == EMAIL


# --- storage -------------------------------------------------------------------------


def test_code_and_email_are_stored_only_as_keyed_hashes(uni_session: Session) -> None:
    sender = FakeSender()
    code = issue(uni_session, sender)
    row = uni_session.scalars(select(EmailVerification)).one()
    stored = b"".join([row.email_hash, row.code_hash])
    assert code.encode() not in stored
    assert EMAIL.encode() not in stored
    assert len(row.code_hash) == 32  # HMAC-SHA256
    assert row.expires_at == T0 + timedelta(minutes=10)
    assert sender.sent[0][0] == EMAIL
    assert code not in sender.sent[0][1]  # not in the subject (lock-screen previews)


def test_codes_are_six_digits_and_vary(uni_session: Session) -> None:
    sender = FakeSender()
    codes = {issue(uni_session, sender, now=T0 + timedelta(minutes=i)) for i in range(20)}
    assert all(re.fullmatch(r"\d{6}", c) for c in codes)
    assert len(codes) > 15


# --- checking codes ------------------------------------------------------------------


def test_right_code_works_once(uni_session: Session) -> None:
    code = issue(uni_session, FakeSender())
    assert otp.check_code(uni_session, KEY, EMAIL, code, now=T0) is CheckResult.OK


def test_wrong_code_is_rejected_and_counted(uni_session: Session) -> None:
    code = issue(uni_session, FakeSender())
    assert otp.check_code(uni_session, KEY, EMAIL, wrong(code), now=T0) is CheckResult.INVALID
    assert uni_session.scalars(select(EmailVerification)).one().attempts == 1
    # A wrong try does not burn the code.
    assert otp.check_code(uni_session, KEY, EMAIL, code, now=T0) is CheckResult.OK


def test_expired_code_is_rejected(uni_session: Session) -> None:
    code = issue(uni_session, FakeSender())
    later = T0 + timedelta(minutes=10)
    assert otp.check_code(uni_session, KEY, EMAIL, code, now=later) is CheckResult.EXPIRED


def test_code_still_works_just_before_expiry(uni_session: Session) -> None:
    code = issue(uni_session, FakeSender())
    almost = T0 + timedelta(minutes=10) - timedelta(seconds=1)
    assert otp.check_code(uni_session, KEY, EMAIL, code, now=almost) is CheckResult.OK


def test_reused_code_is_rejected(uni_session: Session) -> None:
    code = issue(uni_session, FakeSender())
    assert otp.check_code(uni_session, KEY, EMAIL, code, now=T0) is CheckResult.OK
    assert otp.check_code(uni_session, KEY, EMAIL, code, now=T0) is CheckResult.USED


def test_five_wrong_tries_lock_the_code(uni_session: Session) -> None:
    code = issue(uni_session, FakeSender())
    for _ in range(otp.MAX_ATTEMPTS):
        assert otp.check_code(uni_session, KEY, EMAIL, wrong(code), now=T0) is CheckResult.INVALID
    result = otp.check_code(uni_session, KEY, EMAIL, code, now=T0)
    assert result is CheckResult.TOO_MANY_ATTEMPTS


def test_new_code_replaces_the_old_one(uni_session: Session) -> None:
    sender = FakeSender()
    old = issue(uni_session, sender)
    new = issue(uni_session, sender, now=T0 + timedelta(minutes=1))
    if old != new:
        assert otp.check_code(uni_session, KEY, EMAIL, old, now=T0) is CheckResult.INVALID
    assert otp.check_code(uni_session, KEY, EMAIL, new, now=T0) is CheckResult.OK


def test_code_only_works_for_its_own_email(uni_session: Session) -> None:
    # The "other user" case: Rafi's code must not sign in Nadia.
    sender = FakeSender()
    rafi_code = issue(uni_session, sender)
    nadia = f"nadia@{DOMAIN}"
    issue(uni_session, sender, email=nadia)
    nadia_code = sender.last_code()
    if rafi_code != nadia_code:
        assert otp.check_code(uni_session, KEY, nadia, rafi_code, now=T0) is CheckResult.INVALID
    assert otp.check_code(uni_session, KEY, EMAIL, rafi_code, now=T0) is CheckResult.OK


def test_email_with_no_code_is_invalid(uni_session: Session) -> None:
    assert otp.check_code(uni_session, KEY, EMAIL, "123456", now=T0) is CheckResult.INVALID


@pytest.mark.parametrize("bad", ["", "12345", "1234567", "abcdef", "১২৩৪৫৬"])
def test_malformed_code_is_invalid_and_not_counted(uni_session: Session, bad: str) -> None:
    issue(uni_session, FakeSender())
    assert otp.check_code(uni_session, KEY, EMAIL, bad, now=T0) is CheckResult.INVALID
    assert uni_session.scalars(select(EmailVerification)).one().attempts == 0


def test_a_different_key_cannot_check_codes(uni_session: Session) -> None:
    code = issue(uni_session, FakeSender())
    other = SecretStr("another-key-another-key-another-key")
    assert otp.check_code(uni_session, other, EMAIL, code, now=T0) is CheckResult.INVALID
