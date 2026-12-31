"""Coalesce concurrent deliveries in one event loop, without caching failures."""
import asyncio
from collections import OrderedDict
from collections.abc import Awaitable, Callable


class UpdateGuard:
    def __init__(self, capacity: int = 5000):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self._done: OrderedDict[tuple[str, int], None] = OrderedDict()
        self._pending: dict[tuple[str, int], asyncio.Event] = {}

    async def run(self, integration_id: str, update_id: int,
                  handle: Callable[[], Awaitable[None]]) -> None:
        key = (integration_id, update_id)
        while key in self._pending:
            await self._pending[key].wait()
        if key in self._done:
            return
        self._pending[key] = asyncio.Event()
        try:
            await handle()
            self._done[key] = None
            if len(self._done) > self.capacity:
                self._done.popitem(last=False)
        finally:
            self._pending.pop(key).set()
