"""Per-session charge lock (idea §6.6): one staff member charges a table at a time.

In-process by default; with REDIS_URL the key lives in Redis with a TTL (SET NX EX), so several
instances share it (APY-068).
"""

import threading
import time
import uuid
from collections.abc import Callable
from math import ceil

from app.services import redis_backend

DEFAULT_TTL_S = 120  # longer than the pey ladder for a full table; a crashed holder frees it after this


def sesion_key(sesion_id: int) -> str:
    return f"cobro-sesion-{sesion_id}"


class SessionLocks:
    def __init__(self, ttl_s: float = DEFAULT_TTL_S, clock: Callable[[], float] = time.monotonic):
        self.ttl_s, self.clock = ttl_s, clock
        self._held: dict[str, tuple[str, str, float]] = {}  # key -> (token, holder, expires_at)
        self._mutex = threading.Lock()

    def acquire(self, key: str, holder: str) -> str | None:
        """A token when the lock is taken for `holder`, None while someone else holds it."""
        r = redis_backend.client()
        if r is not None:
            token = uuid.uuid4().hex
            return token if r.set(key, f"{token}|{holder}", nx=True, ex=ceil(self.ttl_s)) else None
        with self._mutex:
            if self._live(key):
                return None
            token = uuid.uuid4().hex
            self._held[key] = (token, holder, self.clock() + self.ttl_s)
            return token

    def holder(self, key: str) -> str | None:
        r = redis_backend.client()
        if r is not None:
            value = r.get(key)
            return value.split("|", 1)[1] if value else None
        with self._mutex:
            held = self._live(key)
            return held[1] if held else None

    def release(self, key: str, token: str) -> None:
        """Only the token that took the lock frees it: an expired holder never frees the next one."""
        r = redis_backend.client()
        if r is not None:
            value = r.get(key)
            if value and value.split("|", 1)[0] == token:
                r.delete(key)
            return
        with self._mutex:
            held = self._held.get(key)
            if held and held[0] == token:
                del self._held[key]

    def _live(self, key: str) -> tuple[str, str, float] | None:
        held = self._held.get(key)
        if held and held[2] <= self.clock():
            del self._held[key]
            return None
        return held

    def reset(self) -> None:
        with self._mutex:
            self._held.clear()


cobros = SessionLocks()
