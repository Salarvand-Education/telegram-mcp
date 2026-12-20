"""Channel feed reading and read markers."""

from __future__ import annotations

from typing import Any

from ..errors import ValidationError
from ..serializers import serialize_chat
from .base import BaseService
from .common import is_broadcast_channel, resolve_entity
from .messages import MessagesService


class FeedService(BaseService):
    def __init__(self, manager: Any) -> None:
        super().__init__(manager)
        self._messages = MessagesService(manager)

    async def _broadcast_channel(self, client: Any, channel: str) -> Any:
        entity = await resolve_entity(client, channel)
        if not is_broadcast_channel(entity):
            raise ValidationError(
                "این شناسه یک کانال پخش (broadcast channel) نیست.",
                hint="برای گروه‌ها و سوپرگروه‌ها از list_messages استفاده کنید.",
            )
        return entity

    async def get_channel_feed(
        self,
        *,
        channel: str,
        limit: int = 20,
        offset_id: int = 0,
        min_date: str | None = None,
        max_date: str | None = None,
    ) -> dict[str, Any]:
        client = await self._client()
        entity = await self._broadcast_channel(client, channel)
        result = await self._messages.list_messages(
            chat=channel,
            limit=limit,
            offset_id=offset_id,
            min_date=min_date,
            max_date=max_date,
        )
        return {
            "channel": serialize_chat(entity),
            "posts": result["messages"],
            "count": result["count"],
            "has_more": result["has_more"],
            "next_offset_id": result["next_offset_id"],
        }

    async def mark_channel_read(
        self,
        *,
        channel: str,
        message_id: int | None = None,
        clear_mentions: bool = False,
    ) -> dict[str, Any]:
        client = await self._client()
        await self._broadcast_channel(client, channel)
        result = await self._messages.mark_read(
            chat=channel,
            message_id=message_id,
            clear_mentions=clear_mentions,
        )
        result["channel"] = channel
        return result
