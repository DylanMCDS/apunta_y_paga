"""In-process pub/sub. Topics: `negocio:{id}` and `sesion:{id}`."""

import asyncio
import json
import uuid
from collections import defaultdict

from app.services import redis_backend

_subs: dict[str, set[asyncio.Queue]] = defaultdict(set)


ORIGIN = uuid.uuid4().hex  # this instance; its own Redis echo is ignored


def _deliver(topic: str, event: dict) -> None:
    for q in list(_subs.get(topic, ())):
        q.put_nowait(event)


def publish(topic: str, event: dict) -> None:
    _deliver(topic, event)
    r = redis_backend.client()
    if r is not None:
        r.publish(topic, json.dumps({"origin": ORIGIN, "event": event}, default=str))


def handle_remote(channel: str, raw: str) -> None:
    """A Redis pub/sub message from another instance (call on the server loop)."""
    msg = json.loads(raw)
    if msg.get("origin") != ORIGIN:
        _deliver(channel, msg["event"])


def pump(pubsub) -> int:
    """Drain a redis-py PubSub (psubscribe'd) into local subscribers; returns the messages handled."""
    n = 0
    while (m := pubsub.get_message(ignore_subscribe_messages=True, timeout=0)) is not None:
        handle_remote(m["channel"], m["data"])
        n += 1
    return n


class Subscription:
    def __init__(self, topic: str):
        self.topic = topic
        self.queue: asyncio.Queue = asyncio.Queue()
        _subs[topic].add(self.queue)

    def close(self) -> None:
        _subs[self.topic].discard(self.queue)
        if not _subs[self.topic]:
            del _subs[self.topic]

    async def get(self) -> dict:
        return await self.queue.get()


def subscribe(topic: str) -> Subscription:
    return Subscription(topic)
