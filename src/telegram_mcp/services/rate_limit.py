"""Simple FIFO rate limiter for outgoing Telegram sends."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any


class SendRateLimiter:
    """Serialize outgoing sends and keep them below a per-second rate.

    A value of 0 disables limiting. The limiter is process-wide and uses a
    single lock, so concurrent tool calls wait in a queue instead of bursting.
    """

    def __init__(
        self,
        rate_per_second: float = 20.0,
        *,
        clock: Callable[[], float] | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
    ) -> None:
        self.rate_per_second = max(0.0, float(rate_per_second))
        self._clock = clock or time.monotonic
        self._sleep = sleep or asyncio.sleep
        self._lock = asyncio.Lock()
        self._last_send: float | None = None

    @property
    def interval(self) -> float:
        if self.rate_per_second <= 0:
            return 0.0
        return 1.0 / self.rate_per_second

    async def acquire(self) -> float:
        """Wait for the next send slot. Return the number of seconds waited."""

        if self.rate_per_second <= 0:
            return 0.0
        async with self._lock:
            now = self._clock()
            wait = 0.0
            if self._last_send is not None:
                wait = self._last_send + self.interval - now
            if wait > 0:
                await self._sleep(wait)
                now = self._clock()
            self._last_send = now
            return max(0.0, wait)


async def wait_for_send_slot(manager: Any) -> float:
    """Apply the manager's send limiter when one is configured."""

    limiter = getattr(manager, "send_rate_limiter", None)
    if limiter is None:
        return 0.0
    return await limiter.acquire()
