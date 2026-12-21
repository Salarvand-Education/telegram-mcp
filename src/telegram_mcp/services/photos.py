"""Profile and chat photo listing/download helpers."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from telethon import functions, types

from ..errors import MediaError, ValidationError
from ..serializers import iso, serialize_photo
from .base import BaseService
from .common import input_user, resolve_entity, resolve_input_peer, validate_limit


def _offset(value: int, *, name: str = "offset") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError(f"مقدار {name} باید عدد صحیح نامنفی باشد.")
    return value


class PhotosService(BaseService):
    async def list_profile_photos(
        self,
        *,
        user: str,
        limit: int = 20,
        offset: int = 0,
        max_id: int = 0,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        offset = _offset(offset)
        max_id = _offset(max_id, name="max_id")
        client = await self._client()
        entity = await resolve_entity(client, user)
        result = await client(
            functions.photos.GetUserPhotosRequest(
                user_id=input_user(entity),
                offset=offset,
                max_id=max_id,
                limit=limit + 1,
            )
        )
        raw = list(getattr(result, "photos", None) or [])
        has_more = len(raw) > limit
        page = raw[:limit]
        photos = []
        for photo in page:
            data = serialize_photo(photo) or {}
            data["photo_id"] = data.get("id")
            photos.append(data)
        last = page[-1] if has_more and page else None
        return {
            "user": user,
            "photos": photos,
            "count": len(photos),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
            "next_max_id": getattr(last, "id", None) if last is not None else None,
        }

    async def download_profile_photo(
        self,
        *,
        user: str,
        photo_id: str | int | None = None,
        filename: str | None = None,
    ) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, user)
        result = await client(
            functions.photos.GetUserPhotosRequest(
                user_id=input_user(entity), offset=0, max_id=0, limit=100
            )
        )
        photos = list(getattr(result, "photos", None) or [])
        selected = None
        if photo_id is not None:
            if isinstance(photo_id, bool):
                raise ValidationError("شناسه عکس نامعتبر است.")
            needle = str(photo_id).strip()
            selected = next(
                (item for item in photos if str(getattr(item, "id", "")) == needle), None
            )
            if selected is None:
                raise ValidationError("عکس پروفایل با این شناسه پیدا نشد.")
        else:
            selected = photos[0] if photos else None
        if selected is None:
            raise MediaError("این کاربر عکس پروفایل قابل دانلودی ندارد.")

        download_dir = Path(self._manager.settings.download_dir).expanduser().resolve()
        download_dir.mkdir(parents=True, exist_ok=True)
        if filename is not None:
            if not isinstance(filename, str) or not filename.strip():
                raise ValidationError("نام فایل خالی است.")
            candidate = filename.strip()
            if "/" in candidate or "\\" in candidate or candidate in {".", ".."}:
                raise ValidationError(
                    "نام فایل نباید شامل مسیر باشد.",
                    hint="فقط نام فایل را بفرستید؛ نمونه: avatar.jpg",
                )
            target = download_dir / candidate
            if target.resolve().parent != download_dir:
                raise ValidationError("مسیر فایل باید داخل پوشه دانلود باشد.")
            destination = str(target)
        else:
            entity_id = getattr(entity, "id", "user")
            photo_key = getattr(selected, "id", "photo")
            destination = str(download_dir / f"profile_{entity_id}_{photo_key}.jpg")

        saved_result = await client.download_media(selected, file=destination)
        if not saved_result:
            raise MediaError("دانلود عکس پروفایل ناموفق بود.")
        saved = Path(saved_result).expanduser().resolve()
        if not saved.exists():
            raise MediaError("فایل دانلودشده پیدا نشد.")
        return {
            "user": user,
            "photo_id": str(getattr(selected, "id", "")) or None,
            "path": str(saved),
            "filename": saved.name,
            "size": saved.stat().st_size,
        }

    async def list_chat_photos(
        self,
        *,
        chat: str,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        offset = _offset(offset)
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.SearchRequest(
                peer=peer,
                q="",
                filter=types.InputMessagesFilterChatPhotos(),
                min_date=None,
                max_date=None,
                offset_id=0,
                add_offset=offset,
                limit=limit + 1,
                max_id=0,
                min_id=0,
                hash=0,
            )
        )
        messages = [
            message
            for message in (getattr(result, "messages", None) or [])
            if type(message).__name__ != "MessageEmpty"
        ]
        has_more = len(messages) > limit
        page = messages[:limit]
        items: list[dict[str, Any]] = []
        for message in page:
            action = getattr(message, "action", None)
            photo = getattr(action, "photo", None)
            entry: dict[str, Any] = {
                "message_id": getattr(message, "id", None),
                "date": iso(getattr(message, "date", None) or getattr(action, "date", None)),
                "photo": serialize_photo(photo),
            }
            if entry["photo"] is not None:
                entry["photo_id"] = entry["photo"].get("id")
            items.append(entry)
        return {
            "chat": chat,
            "photos": items,
            "count": len(items),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }
