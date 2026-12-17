import pytest
from pydantic import ValidationError

from app.core.config import Settings

DB_URL = "postgresql+psycopg://kindred:s3cret-pw@localhost:5432/kindred"
HMAC_KEY = "hmac-key-for-config-tests-0123456789"


@pytest.fixture(autouse=True)
def _hmac_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_HMAC_KEY", HMAC_KEY)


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
    s = Settings(_env_file=None)
    for secret in (HMAC_KEY, "r3dis-pw"):
        assert secret not in repr(s)
        assert secret not in str(s.model_dump())
