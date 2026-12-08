"""Settings, read from environment variables (and backend/.env when present).

Every field here must also be listed in backend/.env.example.
"""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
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

    @property
    def json_logs(self) -> bool:
        """Human-readable logs on a laptop, one JSON object per line everywhere else."""
        return self.app_env not in ("local", "test")


@lru_cache
def get_settings() -> Settings:
    return Settings()
