"""APY-068: Redis pub/sub, lock TTL and rate counters against a fake Redis object (no network)."""

import asyncio
import json

import pytest

from app.services import locks, realtime, redis_backend


class FakeRedis:
    """The subset of redis-py the backend uses."""

    def __init__(self):
        self.kv: dict[str, tuple[str, int | None]] = {}
        self.published: list[tuple[str, str]] = []
        self.sets: list[dict] = []
        self.expires: dict[str, int] = {}

    def publish(self, channel, message):
        self.published.append((channel, message))
        return 1

    def set(self, key, value, nx=False, ex=None):
        self.sets.append({"key": key, "nx": nx, "ex": ex})
        if nx and key in self.kv:
            return None
        self.kv[key] = (value, ex)
        return True

    def get(self, key):
        item = self.kv.get(key)
        return item[0] if item else None

    def delete(self, key):
        self.kv.pop(key, None)

    def incr(self, key):
        value, ex = self.kv.get(key, ("0", None))
        self.kv[key] = (str(int(value) + 1), ex)
        return int(value) + 1

    def expire(self, key, seconds):
        self.expires[key] = seconds


@pytest.fixture(autouse=True)
def _reset():
    redis_backend.set_client(None)
    redis_backend.reset_counters()
    yield
    redis_backend.set_client(None)
    redis_backend.reset_counters()


def test_publish_reaches_subscriber_of_other_instance():
    fake = FakeRedis()
    redis_backend.set_client(fake)

    async def scenario():
        sub = realtime.subscribe("sesion:7")
        realtime.publish("sesion:7", {"type": "x", "n": 1})
        assert sub.queue.get_nowait() == {"type": "x", "n": 1}  # local delivery stays immediate
        channel, raw = fake.published[0]
        assert channel == "sesion:7"
        # Another instance's message reaches this instance's subscriber...
        foreign = json.loads(raw)
        foreign["origin"] = "otra-instancia"
        realtime.handle_remote(channel, json.dumps(foreign))
        assert sub.queue.get_nowait() == {"type": "x", "n": 1}
        # ...and this instance ignores its own echo (no duplicates).
        realtime.handle_remote(channel, raw)
        assert sub.queue.empty()
        sub.close()

    asyncio.run(scenario())


def test_lock_uses_redis_ttl():
    fake = FakeRedis()
    redis_backend.set_client(fake)
    lk = locks.SessionLocks(ttl_s=90)
    token = lk.acquire("cobro-sesion-1", "ana")
    assert token
    assert fake.sets[-1] == {"key": "cobro-sesion-1", "nx": True, "ex": 90}
    assert lk.acquire("cobro-sesion-1", "beto") is None
    assert lk.holder("cobro-sesion-1") == "ana"
    lk.release("cobro-sesion-1", "token-ajeno")
    assert lk.holder("cobro-sesion-1") == "ana"
    lk.release("cobro-sesion-1", token)
    assert lk.holder("cobro-sesion-1") is None
    assert lk.acquire("cobro-sesion-1", "beto")


def test_rate_counter_uses_redis_incr_with_ttl():
    fake = FakeRedis()
    redis_backend.set_client(fake)
    assert redis_backend.rate_hit("otp:x", limit=2, window_s=60) is True
    assert redis_backend.rate_hit("otp:x", limit=2, window_s=60) is True
    assert redis_backend.rate_hit("otp:x", limit=2, window_s=60) is False
    assert fake.expires["otp:x"] == 60


def test_in_process_when_redis_url_empty():
    assert redis_backend.client() is None
    lk = locks.SessionLocks()
    assert lk.acquire("k", "ana")
    assert lk.acquire("k", "beto") is None
    assert redis_backend.rate_hit("a", limit=1, window_s=60) is True
    assert redis_backend.rate_hit("a", limit=1, window_s=60) is False
    realtime.publish("sesion:99", {"type": "y"})  # no subscriber, no redis, no error
