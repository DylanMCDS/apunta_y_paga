"""Optional Redis (APY-068). Empty REDIS_URL = everything stays in-process.

`client()` returns a redis-py compatible object or None. Tests inject a fake with `set_client`.
"""

import threading
import time

_client = None
_forced = False  # set_client() was called: do not build one from settings
_mutex = threading.Lock()
_counters: dict[str, tuple[int, float]] = {}  # in-process fallback: key -> (count, window_end)


def client():
    global _client
    if _forced:
        return _client
    if _client is None:
        from app.config import get_settings

        url = get_settings().redis_url
        if not url:
            return None
        import redis  # lazy: only needed when REDIS_URL is set

        _client = redis.Redis.from_url(url, decode_responses=True)
    return _client


def set_client(c) -> None:
    """Inject a client (tests); set_client(None) goes back to reading settings."""
    global _client, _forced
    _client, _forced = c, c is not None


def reset_counters() -> None:
    with _mutex:
        _counters.clear()


def rate_hit(key: str, limit: int, window_s: int) -> bool:
    """Count one hit; False once `limit` hits were already made in the window (TTL key in Redis)."""
    c = client()
    if c is not None:
        n = c.incr(key)
        if n == 1:
            c.expire(key, window_s)
        return n <= limit
    now = time.monotonic()
    with _mutex:
        count, end = _counters.get(key, (0, 0.0))
        if end <= now:
            count, end = 0, now + window_s
        count += 1
        _counters[key] = (count, end)
        return count <= limit
