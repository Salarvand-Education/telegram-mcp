"""Contact management: list, add, delete, block, unblock and deleted accounts."""

from __future__ import annotations

from typing import Any

from telethon import functions, types

from ..errors import ValidationError
from ..serializers import iso, peer_id, serialize_chat, serialize_user
from .base import BaseService
from .cache import get_cache, is_cache_miss
from .common import input_user, resolve_entity, validate_limit


def _offset(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
    return value


def _name_lengths(first_name: str, last_name: str) -> tuple[str, str]:
    first = (first_name or "").strip()
    last = (last_name or "").strip()
    if not first:
        raise ValidationError("نام مخاطب نمی‌تواند خالی باشد.")
    if len(first) > 64 or len(last) > 64:
        raise ValidationError("نام یا نام خانوادگی مخاطب بیشتر از 64 کاراکتر است.")
    return first, last


class ContactsService(BaseService):
    async def list_contacts(
        self,
        *,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=200)
        offset = _offset(offset)
        needle = (search or "").strip().casefold()
        cache = get_cache(self._manager)
        cache_key = ("contacts:list", needle, limit, offset)
        cached = cache.get(cache_key)
        if not is_cache_miss(cached):
            return cached
        client = await self._client()
        result = await client(functions.contacts.GetContactsRequest(hash=0))
        users = list(getattr(result, "users", None) or [])
        if needle:
            filtered = []
            for user in users:
                haystack = " ".join(
                    str(value or "")
                    for value in (
                        getattr(user, "first_name", ""),
                        getattr(user, "last_name", ""),
                        getattr(user, "username", ""),
                        getattr(user, "phone", ""),
                    )
                ).casefold()
                if needle in haystack:
                    filtered.append(user)
            users = filtered
        total = len(users)
        page = users[offset : offset + limit]
        contacts = [serialize_user(user) for user in page]
        has_more = offset + limit < total
        response = {
            "contacts": contacts,
            "count": len(contacts),
            "total": total,
            "search": (search or "").strip() or None,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }
        cache.set(cache_key, response)
        return response

    async def add_contact(
        self,
        *,
        user: str | None = None,
        phone: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
        add_phone_privacy_exception: bool = False,
    ) -> dict[str, Any]:
        from ..client import normalize_phone

        if (user is None or not str(user).strip()) and (phone is None or not str(phone).strip()):
            raise ValidationError("برای افزودن مخاطب، شناسه کاربر (user) یا شماره تلفن (phone) لازم است.")
        client = await self._client()

        if user is None or not str(user).strip():
            normalized_phone = normalize_phone(str(phone))
            first, last = _name_lengths(first_name or "", last_name or "")
            request = functions.contacts.ImportContactsRequest(
                contacts=[
                    types.InputPhoneContact(
                        client_id=0,
                        phone=normalized_phone,
                        first_name=first,
                        last_name=last,
                    )
                ]
            )
            result = await client(request)
            users = list(getattr(result, "users", None) or [])
            get_cache(self._manager).invalidate("contacts:")
            return {
                "added": True,
                "method": "phone",
                "phone": normalized_phone,
                "users": [serialize_user(item) for item in users],
                "count": len(users),
                "privacy_exception": bool(add_phone_privacy_exception),
                "note": "اگر کاربری با این شماره پیدا نشود، تلگرام او را به فهرست دعوت‌های مخاطبین اضافه می‌کند.",
            }

        entity = await resolve_entity(client, user)
        if not (isinstance(entity, types.User) or "User" in type(entity).__name__):
            raise ValidationError("شناسه داده‌شده مربوط به یک کاربر تلگرام نیست.")
        first_raw = first_name if first_name is not None else getattr(entity, "first_name", "")
        last_raw = last_name if last_name is not None else getattr(entity, "last_name", "")
        first, last = _name_lengths(first_raw or "", last_raw or "")
        normalized_phone = normalize_phone(phone) if phone and str(phone).strip() else (getattr(entity, "phone", None) or "")
        await client(
            functions.contacts.AddContactRequest(
                id=input_user(entity),
                first_name=first,
                last_name=last,
                phone=normalized_phone,
                add_phone_privacy_exception=bool(add_phone_privacy_exception) or None,
            )
        )
        get_cache(self._manager).invalidate("contacts:")
        return {
            "added": True,
            "method": "user",
            "user": serialize_user(entity),
            "first_name": first,
            "last_name": last,
            "privacy_exception": bool(add_phone_privacy_exception),
        }

    async def delete_contact(self, *, user: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, user)
        if not (isinstance(entity, types.User) or "User" in type(entity).__name__):
            raise ValidationError("شناسه داده‌شده مربوط به یک کاربر تلگرام نیست.")
        await client(functions.contacts.DeleteContactsRequest(id=[input_user(entity)]))
        get_cache(self._manager).invalidate("contacts:")
        return {"deleted": True, "user_id": getattr(entity, "id", None), "user": serialize_user(entity)}

    async def block_contact(self, *, user: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, user)
        if not (isinstance(entity, types.User) or "User" in type(entity).__name__):
            raise ValidationError("شناسه داده‌شده مربوط به یک کاربر تلگرام نیست.")
        await client(functions.contacts.BlockRequest(id=input_user(entity)))
        return {"blocked": True, "user_id": getattr(entity, "id", None), "user": serialize_user(entity)}

    async def unblock_contact(self, *, user: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, user)
        if not (isinstance(entity, types.User) or "User" in type(entity).__name__):
            raise ValidationError("شناسه داده‌شده مربوط به یک کاربر تلگرام نیست.")
        await client(functions.contacts.UnblockRequest(id=input_user(entity)))
        return {"unblocked": True, "user_id": getattr(entity, "id", None), "user": serialize_user(entity)}

    async def list_blocked_contacts(
        self, *, limit: int = 50, offset: int = 0
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        offset = _offset(offset)
        client = await self._client()
        result = await client(
            functions.contacts.GetBlockedRequest(offset=offset, limit=limit + 1)
        )
        blocked = list(getattr(result, "blocked", None) or [])
        users = list(getattr(result, "users", None) or [])
        chats = list(getattr(result, "chats", None) or [])
        by_id: dict[int, Any] = {}
        for item in [*users, *chats]:
            value = peer_id(item)
            if value is not None:
                by_id[value] = item
        has_more = len(blocked) > limit
        page = blocked[:limit]
        entries: list[dict[str, Any]] = []
        for item in page:
            raw_peer = getattr(item, "peer_id", None)
            pid = peer_id(raw_peer)
            entity = by_id.get(pid) if pid is not None else None
            entry: dict[str, Any] = {
                "peer_id": pid,
                "date": iso(getattr(item, "date", None)),
                "blocked": True,
            }
            if entity is not None:
                if "User" in type(entity).__name__:
                    entry["user"] = serialize_user(entity)
                else:
                    entry["chat"] = serialize_chat(entity)
            entries.append(entry)
        return {
            "blocked": entries,
            "count": len(entries),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def list_deleted_accounts(
        self, *, limit: int = 50, offset: int = 0
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=200)
        offset = _offset(offset)
        client = await self._client()
        deleted: list[Any] = []
        async for dialog in client.iter_dialogs():
            entity = getattr(dialog, "entity", None)
            if entity is not None and "User" in type(entity).__name__ and bool(
                getattr(entity, "deleted", False)
            ):
                deleted.append(entity)
        total = len(deleted)
        page = deleted[offset : offset + limit]
        accounts = [serialize_user(entity) for entity in page]
        has_more = offset + limit < total
        return {
            "accounts": accounts,
            "count": len(accounts),
            "total": total,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
            "note": "این فهرست از گفتگوهای موجود استخراج می‌شود؛ تلگرام API جداگانه‌ای برای همه اکانت‌های حذف‌شده ندارد.",
        }
