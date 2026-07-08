"""Redis-backed rate limiting, applied per-user via a FastAPI dependency."""
import time

import redis.asyncio as redis
from fastapi import Depends

from app.auth.dependencies import get_current_active_user
from app.core.config import settings
from app.core.exceptions import RateLimitExceededError
from app.models.user import User

_redis_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


class RateLimiter:
    """Fixed-window rate limiter: `limit` requests per `window_seconds` per user."""

    def __init__(self, limit: int | None = None, window_seconds: int = 60, key_prefix: str = "ratelimit"):
        self.limit = limit or settings.RATE_LIMIT_PER_MINUTE
        self.window_seconds = window_seconds
        self.key_prefix = key_prefix

    async def __call__(self, user: User = Depends(get_current_active_user)) -> None:
        client = get_redis()
        window = int(time.time() // self.window_seconds)
        key = f"{self.key_prefix}:{user.id}:{window}"

        count = await client.incr(key)
        if count == 1:
            await client.expire(key, self.window_seconds)

        if count > self.limit:
            ttl = await client.ttl(key)
            raise RateLimitExceededError(retry_after=max(ttl, 1))


chat_rate_limiter = RateLimiter(key_prefix="ratelimit:chat")
