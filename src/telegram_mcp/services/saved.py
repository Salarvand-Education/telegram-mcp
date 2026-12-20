"""Saved Messages (bookmarks) helpers."""

from __future__ import annotations

from typing import Any

from ..errors import ValidationError
from ..serializers import serialize_message
from .base import BaseService
from .common import parse_schedule, validate_message_ids
from .messages import _parse_mode


class SavedService(BaseService):
    async def send_to_saved(
        self,
        *,
        text: str,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
    ) -> dict[str, Any]:
        if not isinstance(text, str) or text == "":
            raise ValidationError("متن پیام نمی‌تواند خالی باشد.")
        if len(text) > 4096:
            raise ValidationError("متن پیام بیشتر از 4096 کاراکتر است.")
        schedule = parse_schedule(schedule_date)
        client = await self._client()
        kwargs: dict[str, Any] = {"parse_mode": _parse_mode(parse_mode)}
        if schedule is not None:
            kwargs["schedule"] = schedule
        message = await client.send_message("me", text, **kwargs)
        return {"message": serialize_message(message), "saved": True, "scheduled": schedule is not None}

    async def forward_to_saved(
        self,
        *,
        from_chat: str,
        message_ids: list[int] | int,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        ids = validate_message_ids(message_ids)
        schedule = parse_schedule(schedule_date)
        client = await self._client()
        kwargs: dict[str, Any] = {"from_peer": from_chat, "silent": bool(silent)}
        if schedule is not None:
            kwargs["schedule"] = schedule
        result = await client.forward_messages("me", ids, **kwargs)
        messages = list(result or [])
        return {
            "saved": True,
            "from_chat": from_chat,
            "source_message_ids": ids,
            "messages": [serialize_message(message) for message in messages],
            "count": len(messages),
            "scheduled": schedule is not None,
        }
