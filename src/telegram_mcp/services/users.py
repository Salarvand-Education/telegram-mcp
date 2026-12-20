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

    async def search_users(self, *, query: str, limit: int = 20) -> dict[str, Any]:
        text = (query or "").strip()
        if not text:
            raise ValidationError("عبارت جستجوی کاربر خالی است.")
        limit = validate_limit(limit, maximum=50)
        client = await self._client()
        result = await client(functions.contacts.SearchRequest(q=text, limit=limit))
        users = list(getattr(result, "users", None) or [])[:limit]
        return {
            "query": text,
            "users": [serialize_user(user) for user in users],
            "count": len(users),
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
