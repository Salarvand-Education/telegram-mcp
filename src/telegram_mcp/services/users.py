"""User lookup and profile details."""

from __future__ import annotations

from typing import Any

from telethon import functions, types

from ..errors import ValidationError
from ..serializers import serialize_user
from .base import BaseService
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
        return {
            "query": text,
            "users": [serialize_user(user) for user in page],
            "count": len(page),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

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
