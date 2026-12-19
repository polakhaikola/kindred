"""Settings, read from environment variables (and backend/.env when present).

Every field here must also be listed in backend/.env.example.
"""

from email.utils import parseaddr
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # .env also holds POSTGRES_* values for docker compose; the app ignores them.
        extra="ignore",
    )

    app_env: Literal["local", "test", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Secret because the URL contains the database password: it never appears in
    # repr(), logs or error messages. Read it with .get_secret_value().
    # Hosts such as Render hand out postgres:// or postgresql:// URLs; they are rewritten to
    # use the psycopg driver. With database_sslmode set, sslmode is added unless present.
    database_url: SecretStr
    # "require" on staging and production: TLS between the API and Postgres (security plan).
    database_sslmode: Literal["disable", "prefer", "require"] | None = None

    # Redis holds rate-limit counters (day 8). Secret because the URL can hold a password.
    redis_url: SecretStr = SecretStr("redis://localhost:6379/0")

    # Key for the keyed hashes (HMAC-SHA256) of one-time codes, emails and IP addresses.
    # Without it, a stolen database or Redis dump cannot be brute-forced back to codes or
    # emails. Generate with: python -c "import secrets; print(secrets.token_urlsafe(48))"
    auth_hmac_key: SecretStr = Field(min_length=32)

    # Signs access tokens (JWT, HS256). Separate from auth_hmac_key so either can be rotated
    # alone; rotating it signs everyone out of their access tokens (refresh still works).
    jwt_secret: SecretStr = Field(min_length=32)

    # Store-reviewer test account (day 9): ONE exact email may sign in with a fixed code
    # instead of an emailed one, and only while this flag is on (during an app review).
    # The email must be on a university domain from the allowlist; no code is emailed to it.
    reviewer_login_enabled: bool = False
    reviewer_email: str | None = None
    reviewer_code: SecretStr | None = None

    # How many proxies in front of the app append to X-Forwarded-For. 0 (local): use the
    # socket address. 1 behind one trusted proxy (Render): use the last entry, the address
    # that proxy saw. Entries further left are set by the client and can be forged.
    forwarded_hops: int = Field(default=0, ge=0, le=3)

    # Outgoing email (day 8; Brevo on staging since day 12).
    # - smtp: locally Mailpit (docker compose), inbox at http://localhost:8025.
    # - brevo: Brevo's HTTPS API. Render's free web services block outbound SMTP ports
    #   (25, 465, 587), so staging sends over HTTPS. email_from must be a sender address
    #   verified in Brevo.
    email_provider: Literal["smtp", "brevo"] = "smtp"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_starttls: bool = False
    brevo_api_key: SecretStr | None = None
    email_from: str = "Kindred <no-reply@kindred.local>"

    @model_validator(mode="after")
    def _normalize_database_url(self) -> "Settings":
        url = make_url(self.database_url.get_secret_value())
        if url.drivername in ("postgres", "postgresql"):
            url = url.set(drivername="postgresql+psycopg")
        if self.database_sslmode and "sslmode" not in url.query:
            url = url.update_query_dict({"sslmode": self.database_sslmode})
        self.database_url = SecretStr(url.render_as_string(hide_password=False))
        return self

    @model_validator(mode="after")
    def _check_email_from(self) -> "Settings":
        # A missing BREVO_API_KEY is not checked here on purpose: the API must still start
        # (health, sign-in with existing sessions) while the key is being set up. Sending
        # then fails with a 503 and a log line instead.
        _name, address = parseaddr(self.email_from)
        if "@" not in address:
            raise ValueError("EMAIL_FROM must contain an address, e.g. Kindred <me@example.com>")
        return self

    @model_validator(mode="after")
    def _check_reviewer_login(self) -> "Settings":
        if not self.reviewer_login_enabled:
            return self
        if not self.reviewer_email or "@" not in self.reviewer_email:
            raise ValueError("REVIEWER_LOGIN_ENABLED needs REVIEWER_EMAIL (one exact address)")
        code = self.reviewer_code.get_secret_value() if self.reviewer_code else ""
        if not (len(code) == 6 and code.isascii() and code.isdigit()):
            raise ValueError("REVIEWER_LOGIN_ENABLED needs REVIEWER_CODE: exactly 6 digits")
        self.reviewer_email = self.reviewer_email.strip().lower()
        return self

    @property
    def json_logs(self) -> bool:
        """Human-readable logs on a laptop, one JSON object per line everywhere else."""
        return self.app_env not in ("local", "test")


@lru_cache
def get_settings() -> Settings:
    return Settings()
