import pytest
from pydantic import ValidationError

from app.core.config import Settings

DB_URL = "postgresql+psycopg://kindred:s3cret-pw@localhost:5432/kindred"
HMAC_KEY = "hmac-key-for-config-tests-0123456789"
JWT_SECRET = "jwt-secret-for-config-tests-0123456789"


@pytest.fixture(autouse=True)
def _auth_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_HMAC_KEY", HMAC_KEY)
    monkeypatch.setenv("JWT_SECRET", JWT_SECRET)


def test_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setenv("DATABASE_URL", DB_URL)

    s = Settings(_env_file=None)

    assert s.app_env == "staging"
    assert s.log_level == "WARNING"
    assert s.database_url.get_secret_value() == DB_URL
    assert s.json_logs is True


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_database_password_never_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)

    s = Settings(_env_file=None)

    assert "s3cret-pw" not in repr(s)
    assert "s3cret-pw" not in str(s.model_dump())


def test_unknown_app_env_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.setenv("APP_ENV", "prod")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_auth_hmac_key_is_required_and_long(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.delenv("AUTH_HMAC_KEY")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    monkeypatch.setenv("AUTH_HMAC_KEY", "too-short")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_secrets_never_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.setenv("REDIS_URL", "redis://:r3dis-pw@localhost:6379/0")
    monkeypatch.setenv("REVIEWER_LOGIN_ENABLED", "true")
    monkeypatch.setenv("REVIEWER_EMAIL", "reviewer@student.example.edu")
    monkeypatch.setenv("REVIEWER_CODE", "246810")
    s = Settings(_env_file=None)
    for secret in (HMAC_KEY, JWT_SECRET, "r3dis-pw", "246810"):
        assert secret not in repr(s)
        assert secret not in str(s.model_dump())


def test_jwt_secret_is_required_and_long(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.delenv("JWT_SECRET")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    monkeypatch.setenv("JWT_SECRET", "too-short")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_reviewer_login_is_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    assert Settings(_env_file=None).reviewer_login_enabled is False


@pytest.mark.parametrize(
    ("email", "code"),
    [
        (None, "246810"),  # no email
        ("reviewer@student.example.edu", None),  # no code
        ("reviewer@student.example.edu", "12345"),  # too short
        ("reviewer@student.example.edu", "abcdef"),  # not digits
        ("not-an-email", "246810"),
    ],
)
def test_reviewer_login_needs_one_email_and_a_six_digit_code(
    monkeypatch: pytest.MonkeyPatch, email: str | None, code: str | None
) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.setenv("REVIEWER_LOGIN_ENABLED", "true")
    if email:
        monkeypatch.setenv("REVIEWER_EMAIL", email)
    if code:
        monkeypatch.setenv("REVIEWER_CODE", code)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_reviewer_email_is_normalized(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.setenv("REVIEWER_LOGIN_ENABLED", "true")
    monkeypatch.setenv("REVIEWER_EMAIL", " Reviewer@Student.Example.EDU ")
    monkeypatch.setenv("REVIEWER_CODE", "246810")
    assert Settings(_env_file=None).reviewer_email == "reviewer@student.example.edu"


@pytest.mark.parametrize(
    "raw",
    [
        "postgres://u:p@db.internal:5432/kindred",  # what Render hands out
        "postgresql://u:p@db.internal:5432/kindred",
        "postgresql+psycopg://u:p@db.internal:5432/kindred",
    ],
)
def test_database_url_uses_the_psycopg_driver(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setenv("DATABASE_URL", raw)
    url = Settings(_env_file=None).database_url.get_secret_value()
    assert url == "postgresql+psycopg://u:p@db.internal:5432/kindred"


def test_database_sslmode_is_added(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db.internal:5432/kindred")
    monkeypatch.setenv("DATABASE_SSLMODE", "require")
    url = Settings(_env_file=None).database_url.get_secret_value()
    assert url == "postgresql+psycopg://u:p@db.internal:5432/kindred?sslmode=require"


def test_database_sslmode_in_the_url_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db/kindred?sslmode=verify-full")
    monkeypatch.setenv("DATABASE_SSLMODE", "require")
    assert Settings(_env_file=None).database_url.get_secret_value().endswith("verify-full")


def test_database_password_stays_hidden_after_rewriting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgres://u:s3cret-pw@db/kindred")
    s = Settings(_env_file=None)
    assert "s3cret-pw" not in repr(s)
    assert "s3cret-pw" in s.database_url.get_secret_value()


@pytest.mark.parametrize("hops", ["-1", "4"])
def test_forwarded_hops_is_bounded(monkeypatch: pytest.MonkeyPatch, hops: str) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.setenv("FORWARDED_HOPS", hops)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
