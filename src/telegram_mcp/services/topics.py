"""Forum topics in supergroups: list, create, edit and send messages."""

from __future__ import annotations

import secrets
from typing import Any

from telethon import functions, types

from ..errors import ValidationError
from ..serializers import iso, peer_id, serialize_message
from .base import BaseService
from .common import (
    parse_iso_datetime,
    parse_schedule,
    resolve_entity,
    resolve_input_peer,
    validate_limit,
    validate_message_ids,
)
from .messages import _parse_mode


def serialize_topic(topic: Any, root_message: Any = None, entity: Any = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": getattr(topic, "id", None),
        "title": getattr(topic, "title", None),
        "icon_color": getattr(topic, "icon_color", None),
        "icon_emoji_id": str(getattr(topic, "icon_emoji_id"))
        if getattr(topic, "icon_emoji_id", None) is not None
        else None,
        "date": iso(getattr(topic, "date", None)),
        "top_message_id": getattr(topic, "top_message", None),
        "read_inbox_max_id": getattr(topic, "read_inbox_max_id", None),
        "read_outbox_max_id": getattr(topic, "read_outbox_max_id", None),
        "unread_count": int(getattr(topic, "unread_count", 0) or 0),
        "unread_mentions_count": int(getattr(topic, "unread_mentions_count", 0) or 0),
        "unread_reactions_count": int(getattr(topic, "unread_reactions_count", 0) or 0),
        "closed": bool(getattr(topic, "closed", False)),
        "pinned": bool(getattr(topic, "pinned", False)),
        "hidden": bool(getattr(topic, "hidden", False)),
        "short": bool(getattr(topic, "short", False)),
        "peer_id": peer_id(getattr(topic, "peer", None)),
    }
    if root_message is not None:
        data["root_message"] = serialize_message(root_message, entity)
    return data


def _extract_created_topic_id(result: Any) -> int | None:
    for update in getattr(result, "updates", None) or []:
        message = getattr(update, "message", None)
        if message is None:
            continue
        action = getattr(message, "action", None)
        if action is not None and type(action).__name__.startswith("MessageActionTopic"):
            message_id = getattr(message, "id", None)
            if isinstance(message_id, int):
                return message_id
    messages = getattr(result, "messages", None) or []
    for message in messages:
        action = getattr(message, "action", None)
        if action is not None and type(action).__name__.startswith("MessageActionTopic"):
            message_id = getattr(message, "id", None)
            if isinstance(message_id, int):
                return message_id
    return None


class TopicsService(BaseService):
    async def _forum_channel(self, client: Any, chat: str) -> Any:
        entity = await resolve_entity(client, chat)
        if not (isinstance(entity, types.Channel) or "Channel" in type(entity).__name__):
            raise ValidationError("تاپیک‌ها فقط در سوپرگروه‌های دارای قابلیت انجمن (forum) وجود دارند.")
        return entity

    async def list_forum_topics(
        self,
        *,
        chat: str,
        query: str | None = None,
        limit: int = 20,
        offset_topic: int = 0,
        offset_id: int = 0,
        offset_date: str | None = None,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        if isinstance(offset_topic, bool) or not isinstance(offset_topic, int) or offset_topic < 0:
            raise ValidationError("مقدار offset_topic باید عدد صحیح نامنفی باشد.")
        if isinstance(offset_id, bool) or not isinstance(offset_id, int) or offset_id < 0:
            raise ValidationError("مقدار offset_id باید عدد صحیح نامنفی باشد.")
        offset_dt = parse_iso_datetime(offset_date, field_name="offset_date") if offset_date else None
        client = await self._client()
        await self._forum_channel(client, chat)
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.GetForumTopicsRequest(
                peer=peer,
                offset_date=offset_dt,
                offset_id=offset_id,
                offset_topic=offset_topic,
                limit=limit + 1,
                q=(query or "").strip() or None,
            )
        )
        topics = list(getattr(result, "topics", None) or [])
        messages = list(getattr(result, "messages", None) or [])
        by_id = {getattr(message, "id", None): message for message in messages}
        has_more = len(topics) > limit
        page = topics[:limit]
        entity = await resolve_entity(client, chat)
        items = [
            serialize_topic(topic, by_id.get(getattr(topic, "top_message", None)), entity)
            for topic in page
        ]
        return {
            "chat": chat,
            "topics": items,
            "count": len(items),
            "has_more": has_more,
            "next_offset_topic": items[-1]["id"] if has_more and items else None,
        }

    async def create_forum_topic(
        self,
        *,
        chat: str,
        title: str,
        icon_color: int | None = None,
        icon_emoji_id: int | None = None,
    ) -> dict[str, Any]:
        clean_title = (title or "").strip() if isinstance(title, str) else ""
        if not clean_title:
            raise ValidationError("عنوان تاپیک نمی‌تواند خالی باشد.")
        if len(clean_title) > 128:
            raise ValidationError("عنوان تاپیک بیشتر از 128 کاراکتر است.")
        if icon_color is not None and (
            isinstance(icon_color, bool) or not isinstance(icon_color, int) or not 0 <= icon_color <= 0xFFFFFF
        ):
            raise ValidationError("رنگ آیکون تاپیک باید عددی بین 0 تا 16777215 باشد.")
        client = await self._client()
        entity = await self._forum_channel(client, chat)
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.CreateForumTopicRequest(
            peer=peer,
            title=clean_title,
            icon_color=icon_color,
            icon_emoji_id=icon_emoji_id,
            random_id=secrets.randbits(63),
        )
        result = await client(request)
        topic_id = _extract_created_topic_id(result)
        created_message = None
        for update in getattr(result, "updates", None) or []:
            message = getattr(update, "message", None)
            if message is not None and getattr(message, "id", None) == topic_id:
                created_message = message
                break
        return {
            "chat": chat,
            "created": True,
            "topic_id": topic_id,
            "title": clean_title,
            "icon_color": icon_color,
            "icon_emoji_id": str(icon_emoji_id) if icon_emoji_id is not None else None,
            "root_message": serialize_message(created_message, entity)
            if created_message is not None
            else None,
        }

    async def edit_forum_topic(
        self,
        *,
        chat: str,
        topic_id: int,
        title: str | None = None,
        icon_emoji_id: int | None = None,
        closed: bool | None = None,
        hidden: bool | None = None,
    ) -> dict[str, Any]:
        topic_id = validate_message_ids(topic_id)[0]
        if title is None and icon_emoji_id is None and closed is None and hidden is None:
            raise ValidationError("حداقل یکی از فیلدهای title، icon_emoji_id، closed یا hidden لازم است.")
        clean_title = None
        if title is not None:
            clean_title = title.strip() if isinstance(title, str) else ""
            if not clean_title:
                raise ValidationError("عنوان تاپیک نمی‌تواند خالی باشد.")
            if len(clean_title) > 128:
                raise ValidationError("عنوان تاپیک بیشتر از 128 کاراکتر است.")
        client = await self._client()
        await self._forum_channel(client, chat)
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.EditForumTopicRequest(
                peer=peer,
                topic_id=topic_id,
                title=clean_title,
                icon_emoji_id=icon_emoji_id,
                closed=closed,
                hidden=hidden,
            )
        )
        return {
            "chat": chat,
            "topic_id": topic_id,
            "edited": True,
            "title": clean_title,
            "icon_emoji_id": str(icon_emoji_id) if icon_emoji_id is not None else None,
            "closed": closed,
            "hidden": hidden,
            "result_type": type(result).__name__ if result is not None else None,
        }

    async def send_topic_message(
        self,
        *,
        chat: str,
        topic_id: int,
        text: str,
        reply_to: int | None = None,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
        link_preview: bool = True,
    ) -> dict[str, Any]:
        topic_id = validate_message_ids(topic_id)[0]
        if not isinstance(text, str) or text == "":
            raise ValidationError("متن پیام نمی‌تواند خالی باشد.")
        if len(text) > 4096:
            raise ValidationError("متن پیام بیشتر از 4096 کاراکتر است.")
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        mode = _parse_mode(parse_mode)
        schedule = parse_schedule(schedule_date)
        client = await self._client()
        await self._forum_channel(client, chat)
        reply_header: Any
        if reply_to is not None:
            reply_header = types.InputReplyToMessage(
                reply_to_msg_id=reply_to, top_msg_id=topic_id
            )
        else:
            reply_header = types.InputReplyToMessage(reply_to_msg_id=topic_id)
        kwargs: dict[str, Any] = {
            "reply_to": reply_header,
            "parse_mode": mode,
            "link_preview": bool(link_preview),
            "silent": bool(silent),
        }
        if schedule is not None:
            kwargs["schedule"] = schedule
        message = await client.send_message(chat, text, **kwargs)
        return {
            "chat": chat,
            "topic_id": topic_id,
            "reply_to_message_id": reply_to,
            "scheduled": schedule is not None,
            "message": serialize_message(message),
        }
