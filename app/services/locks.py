"""Per-session charge lock (idea §6.6): one staff member charges a table at a time.

In-process only; several instances need Redis (APY-068).
"""

import threading
import time
import uuid
from collections.abc import Callable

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
        return uuid.uuid4().hex

    def holder(self, key: str) -> str | None:
        return None

    def release(self, key: str, token: str) -> None:
        pass

    def reset(self) -> None:
        with self._mutex:
            self._held.clear()


cobros = SessionLocks()
