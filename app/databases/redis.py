"""The cache Redis: rate limits, sign-ins in progress and token counts. Celery's queue is a separate Redis."""

from functools import lru_cache

from redis import Redis

from app.core.config import get_settings
from app.core.exceptions import TooManyRequestsError


@lru_cache
def get_cache() -> Redis:
    return Redis.from_url(get_settings().cache_url, decode_responses=True, socket_timeout=5, socket_connect_timeout=5)


def limit_rate(name: str, who: str, most: int, seconds: int) -> None:
    """At most `most` calls in every window of `seconds`."""
    key = f"rate:{name}:{who}"
    with get_cache().pipeline() as pipe:
        pipe.incr(key)
        pipe.expire(key, seconds, nx=True)
        count = pipe.execute()[0]
    if count > most:
        raise TooManyRequestsError("That is a lot at once. Please wait a moment and try again.")
