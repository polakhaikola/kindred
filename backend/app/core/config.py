"""Settings, read from environment variables (and backend/.env when present).

Every field here must also be listed in backend/.env.example.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    database_url: SecretStr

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

    # Outgoing email. Locally this is Mailpit (docker compose); see http://localhost:8025.
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_starttls: bool = False
    email_from: str = "Kindred <no-reply@kindred.local>"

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
