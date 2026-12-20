"""Base class for Telegram services."""

from __future__ import annotations

from typing import Any


class BaseService:
    """A service resolves the authorized Telethon client from the manager."""

    def __init__(self, manager: Any) -> None:
        self._manager = manager

    async def _client(self) -> Any:
        return await self._manager.get_client()
