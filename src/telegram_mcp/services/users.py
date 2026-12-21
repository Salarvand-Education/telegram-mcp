"""User lookup and profile details."""

from __future__ import annotations

from typing import Any

from telethon import functions, types

from ..errors import ValidationError
from ..serializers import serialize_chat, serialize_user
from .base import BaseService
from .cache import get_cache, is_cache_miss
from .common import input_user, resolve_entity, validate_limit


class UsersService(BaseService):
    async def get_me(self) -> dict[str, Any]:
        client = await self._client()
        me = await client.get_me()
        if me is None:
            raise ValidationError("اطلاعات حساب فعلی دریافت نشد.")
        return {"user": serialize_user(me)}

    async def search_users(
        self, *, query: str, limit: int = 20, offset: int = 0
    ) -> dict[str, Any]:
        text = (query or "").strip()
        if not text:
            raise ValidationError("عبارت جستجوی کاربر خالی است.")
        limit = validate_limit(limit, maximum=50)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        cache = get_cache(self._manager)
        cache_key = ("users:search", text, limit, offset)
        cached = cache.get(cache_key)
        if not is_cache_miss(cached):
            return cached
        client = await self._client()
        request_limit = limit if offset == 0 else min(offset + limit + 1, 50)
        result = await client(functions.contacts.SearchRequest(q=text, limit=request_limit))
        matched = list(getattr(result, "users", None) or [])
        if offset == 0:
            has_more = len(matched) >= limit
            page = matched[:limit]
        else:
            has_more = len(matched) > offset + limit
            page = matched[offset : offset + limit]
        response = {
            "query": text,
            "users": [serialize_user(user) for user in page],
            "count": len(page),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }
        cache.set(cache_key, response)
        return response

    async def search_public(
        self,
        *,
        query: str,
        limit: int = 20,
        offset: int = 0,
        include_broadcasts: bool | None = None,
        include_bots: bool | None = None,
    ) -> dict[str, Any]:
        """Search globally for public users, groups and channels."""

        text = (query or "").strip()
        if not text:
            raise ValidationError("عبارت جستجوی عمومی خالی است.")
        limit = validate_limit(limit, maximum=50)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        cache = get_cache(self._manager)
        cache_key = (
            "users:public",
            text,
            limit,
            offset,
            include_broadcasts,
            include_bots,
        )
        cached = cache.get(cache_key)
        if not is_cache_miss(cached):
            return cached
        fetch_limit = min(50, offset + limit + 1)
        client = await self._client()
        result = await client(
            functions.contacts.SearchRequest(
                q=text,
                limit=fetch_limit,
                broadcasts=include_broadcasts,
                bots=include_bots,
            )
        )
        users = list(getattr(result, "users", None) or [])
        chats = [
            item
            for item in (getattr(result, "chats", None) or [])
            if "Channel" in type(item).__name__ or "Chat" in type(item).__name__
        ]
        combined: list[tuple[str, Any]] = [("chat", item) for item in chats] + [
            ("user", item) for item in users
        ]
        total = len(combined)
        page = combined[offset : offset + limit]
        serialized: list[dict[str, Any]] = []
        for kind, item in page:
            if kind == "chat":
                entry = serialize_chat(item)
                entry.setdefault("kind", "chat")
            else:
                entry = serialize_user(item)
                entry.setdefault("kind", "user")
            serialized.append(entry)
        response = {
            "query": text,
            "results": serialized,
            "users_count": sum(1 for item in users),
            "chats_count": len(chats),
            "count": len(serialized),
            "total": total,
            "has_more": offset + limit < total,
            "next_offset": offset + limit if offset + limit < total else None,
        }
        cache.set(cache_key, response)
        return response

    async def get_user_info(self, *, user: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, user)
        if not (isinstance(entity, types.User) or "User" in type(entity).__name__):
            raise ValidationError(
                "این شناسه مربوط به کاربر نیست.",
                hint="برای گروه یا کانال از get_chat_info استفاده کنید.",
            )
        full_user = None
        source = entity
        try:
            full = await client(functions.users.GetFullUserRequest(id=input_user(entity)))
            full_user = getattr(full, "full_user", None)
            richer_user = getattr(full_user, "user", None)
            if isinstance(richer_user, types.User) or "User" in type(richer_user).__name__:
                source = richer_user
        except Exception as exc:
            if "RPCError" not in [klass.__name__ for klass in type(exc).__mro__]:
                raise
        return {"user": serialize_user(source, full_user)}
