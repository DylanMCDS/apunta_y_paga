"""In-process pub/sub. Topics: `negocio:{id}` and `sesion:{id}`."""

import asyncio
from collections import defaultdict

_subs: dict[str, set[asyncio.Queue]] = defaultdict(set)


def publish(topic: str, event: dict) -> None:
    for q in list(_subs.get(topic, ())):
        q.put_nowait(event)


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
