"""Fixed-window rate limits in Redis.

Keys carry only a keyed hash of the email or IP, never the value itself, and expire
with their window. If Redis is unreachable the caller gets an error and must refuse
the request (fail closed): an outage must not switch the limits off.
"""

import time
from dataclasses import dataclass

from redis import Redis


@dataclass(frozen=True)
class Limit:
    name: str  # e.g. "otp-email-hour"; part of the Redis key
    max_hits: int
    window_seconds: int


class RateLimitedError(Exception):
    def __init__(self, limit: Limit, retry_after: int) -> None:
        super().__init__(f"rate limited: {limit.name}")
        self.limit = limit
        self.retry_after = retry_after


def hit(redis: Redis, limit: Limit, subject: bytes, now: float | None = None) -> None:
    """Count one request for `subject` (a keyed hash). Raise RateLimitedError when over."""
    now = time.time() if now is None else now
    window = int(now // limit.window_seconds)
    key = f"rl:{limit.name}:{subject.hex()}:{window}"
    pipe = redis.pipeline(transaction=True)
    pipe.incr(key)
    pipe.expire(key, limit.window_seconds)
    count = int(pipe.execute()[0])
    if count > limit.max_hits:
        retry_after = max(1, int((window + 1) * limit.window_seconds - now))
        raise RateLimitedError(limit, retry_after)
