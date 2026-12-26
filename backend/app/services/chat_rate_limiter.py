from functools import lru_cache
from uuid import uuid4

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings

MAX_MESSAGES = 5
WINDOW_MS = 10_000

_SLIDING_WINDOW_SCRIPT = """
local time = redis.call('TIME')
local now_ms = (tonumber(time[1]) * 1000) + math.floor(tonumber(time[2]) / 1000)
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[1])

redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now_ms - window_ms)
local count = redis.call('ZCARD', KEYS[1])
if count >= limit then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    return {0, math.max(1, tonumber(oldest[2]) + window_ms - now_ms)}
end

redis.call('ZADD', KEYS[1], now_ms, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window_ms)
return {1, 0}
"""


class RateLimitExceeded(Exception):
    def __init__(self, retry_after_ms: int) -> None:
        self.retry_after_ms = retry_after_ms
        super().__init__("Chat rate limit exceeded")


class RateLimiterUnavailable(Exception):
    """Raised when Redis cannot enforce the chat rate limit."""


@lru_cache(maxsize=1)
def get_redis_client() -> Redis:
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def enforce_chat_rate_limit(user_id: str, redis: Redis) -> None:
    """Allow at most five accepted messages per user in a rolling ten-second window."""
    key = f"krikbuzz:chat-rate:{user_id}"
    try:
        result = redis.eval(_SLIDING_WINDOW_SCRIPT, 1, key, MAX_MESSAGES, WINDOW_MS, str(uuid4()))
    except (RedisError, OSError) as exc:
        raise RateLimiterUnavailable from exc

    if not isinstance(result, list | tuple) or len(result) != 2:
        raise RateLimiterUnavailable("Redis returned an invalid rate-limit result")
    allowed, retry_after_ms = int(result[0]), int(result[1])
    if allowed != 1:
        raise RateLimitExceeded(retry_after_ms)
