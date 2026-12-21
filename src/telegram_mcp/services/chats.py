"""Chat and dialog operations."""

from __future__ import annotations

import logging
from typing import Any

from telethon import functions, types

from ..errors import ValidationError
from ..serializers import peer_id, serialize_chat, serialize_dialog
from .base import BaseService
from .cache import get_cache, is_cache_miss
from .common import input_user, resolve_entity, resolve_input_peer, validate_limit

logger = logging.getLogger(__name__)

CHAT_TYPES = {"all", "private", "group", "supergroup", "channel"}


class ChatsService(BaseService):
    async def list_chats(
        self,
        *,
        chat_type: str = "all",
        archived: bool | None = None,
        pinned_only: bool = False,
        unread_only: bool = False,
        limit: int = 20,
        offset_id: int = 0,
        folder_id: int | None = None,
    ) -> dict[str, Any]:
        if chat_type not in CHAT_TYPES:
            raise ValidationError(
                "نوع چت نامعتبر است.",
                hint="مقادیر مجاز: all، private، group، supergroup، channel",
            )
        limit = validate_limit(limit, maximum=100)
        if offset_id < 0:
            raise ValidationError("مقدار offset_id نمی‌تواند منفی باشد.")
        if folder_id is not None and folder_id < 0:
            raise ValidationError("شناسه پوشه نامعتبر است.")

        cache = get_cache(self._manager)
        cache_key = (
            "chats:list",
            chat_type,
            archived,
            bool(pinned_only),
            bool(unread_only),
            limit,
            offset_id,
            folder_id,
        )
        cached = cache.get(cache_key)
        if not is_cache_miss(cached):
            return cached

        client = await self._client()
        kwargs: dict[str, Any] = {"offset_id": offset_id}
        if folder_id is not None:
            kwargs["folder"] = folder_id
        else:
            kwargs["archived"] = archived

        matched: list[dict[str, Any]] = []
        async for dialog in client.iter_dialogs(**kwargs):
            data = serialize_dialog(dialog)
            if chat_type != "all" and data["type"] != chat_type:
                continue
            if pinned_only and not data["pinned"]:
                continue
            if unread_only and (data["unread_count"] or 0) <= 0 and (data["unread_mentions_count"] or 0) <= 0:
                continue
            matched.append(data)
            if len(matched) >= limit + 1:
                break

        has_more = len(matched) > limit
        page = matched[:limit]
        result = {
            "chats": page,
            "count": len(page),
            "has_more": has_more,
            "next_offset_id": page[-1]["top_message_id"] if has_more and page else None,
        }
        cache.set(cache_key, result)
        return result

    async def search_chats(
        self,
        *,
        query: str,
        limit: int = 20,
        archived: bool | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        text = (query or "").strip()
        if not text:
            raise ValidationError("عبارت جستجو خالی است.")
        limit = validate_limit(limit, maximum=50)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        needle = text.casefold()
        cache = get_cache(self._manager)
        cache_key = ("chats:search", text, limit, archived, offset)
        cached = cache.get(cache_key)
        if not is_cache_miss(cached):
            return cached
        client = await self._client()

        matched: list[dict[str, Any]] = []
        target = offset + limit + 1
        async for dialog in client.iter_dialogs(archived=archived):
            data = serialize_dialog(dialog)
            chat = data.get("chat") or {}
            haystack = [
                str(data.get("name") or ""),
                str(data.get("title") or ""),
                str(chat.get("username") or ""),
                " ".join(chat.get("usernames") or []),
                str(chat.get("first_name") or ""),
                str(chat.get("last_name") or ""),
            ]
            if any(needle in value.casefold() for value in haystack if value):
                matched.append(data)
                if len(matched) >= target:
                    break
        has_more = len(matched) > offset + limit
        found = matched[offset : offset + limit]
        result = {
            "query": text,
            "chats": found,
            "count": len(found),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }
        cache.set(cache_key, result)
        return result

    async def get_chat_info(self, *, chat: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, chat)
        full: Any = None

        try:
            if isinstance(entity, types.Channel) or (
                "Channel" in type(entity).__name__ and "Forbidden" not in type(entity).__name__
            ):
                full = await client(functions.channels.GetFullChannelRequest(entity))
            elif isinstance(entity, types.Chat) or type(entity).__name__ == "Chat":
                full = await client(functions.messages.GetFullChatRequest(entity.id))
            elif isinstance(entity, types.User) or "User" in type(entity).__name__:
                full = await client(functions.users.GetFullUserRequest(input_user(entity)))
        except Exception as exc:
            # Public info is still useful when full info is not accessible.
            if "RPCError" not in [klass.__name__ for klass in type(exc).__mro__]:
                raise
            logger.debug("Full chat info unavailable for %s: %s", type(entity).__name__, type(exc).__name__)
            full = None

        return {"chat": serialize_chat(entity, full)}

    async def archive_chat(self, *, chat: str, archived: bool = True) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, chat)
        await client.edit_folder(entity, 1 if archived else 0)
        get_cache(self._manager).invalidate("chats:")
        return {"chat_id": getattr(entity, "id", None), "archived": archived}

    async def pin_chat(self, *, chat: str, pinned: bool = True) -> dict[str, Any]:
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.ToggleDialogPinRequest(
            peer=types.InputDialogPeer(peer), pinned=pinned
        )
        await client(request)
        get_cache(self._manager).invalidate("chats:")
        return {"chat_id": peer_id(peer), "pinned": pinned}

    async def mark_chat_unread(self, *, chat: str, unread: bool = True) -> dict[str, Any]:
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.MarkDialogUnreadRequest(
            peer=types.InputDialogPeer(peer), unread=unread
        )
        await client(request)
        get_cache(self._manager).invalidate("chats:")
        return {"chat": chat, "unread": unread}
