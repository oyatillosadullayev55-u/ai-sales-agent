import asyncio
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from app.services.update_guard import UpdateGuard


class UpdateGuardTests(IsolatedAsyncioTestCase):
    async def test_scope_and_fifo(self):
        guard, handle = UpdateGuard(2), AsyncMock()
        for bot, number in [('a', 1), ('b', 1), ('a', 1), ('a', 2), ('b', 1)]:
            await guard.run(bot, number, handle)
        self.assertEqual(handle.await_count, 3)
        await guard.run('a', 1, handle)
        self.assertEqual(handle.await_count, 4)

    async def test_failed_or_cancelled_delivery_can_retry(self):
        guard = UpdateGuard()
        for error in (ValueError, asyncio.CancelledError):
            with self.assertRaises(error):
                await guard.run('a', 0, AsyncMock(side_effect=error))
        retry = AsyncMock()
        await guard.run('a', 0, retry)
        retry.assert_awaited_once()

    async def test_simultaneous_duplicates_wait_for_success(self):
        guard = UpdateGuard()
        started, release = asyncio.Event(), asyncio.Event()

        async def slow():
            started.set()
            await release.wait()

        first = asyncio.create_task(guard.run('a', 4, slow))
        await started.wait()
        other = AsyncMock()
        second = asyncio.create_task(guard.run('a', 4, other))
        await asyncio.sleep(0)
        self.assertFalse(second.done())
        release.set()
        await asyncio.gather(first, second)
        other.assert_not_awaited()
