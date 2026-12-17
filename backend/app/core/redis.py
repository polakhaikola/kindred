"""Redis client, used for rate-limit counters. Holds no personal data in clear."""

from functools import lru_cache

from redis import Redis

from app.core.config import get_settings


@lru_cache
def get_redis() -> Redis:
    """FastAPI dependency. Short timeouts: a Redis outage fails fast (and closed)."""
    return Redis.from_url(
        get_settings().redis_url.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=2,
    )
