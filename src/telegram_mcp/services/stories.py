"""Stories, nearby users and close-related presence helpers."""

from __future__ import annotations

import mimetypes
import os
import secrets
from pathlib import Path
from typing import Any

from telethon import functions, types

from ..errors import MediaError, MessageNotFoundError, ValidationError
from ..serializers import (
    display_name,
    iso,
    peer_id,
    serialize_chat,
    serialize_media,
    serialize_peer,
    serialize_user,
)
from .base import BaseService
from .common import resolve_entity, resolve_input_peer, validate_limit

STORY_PRIVACY = {
    "all": types.InputPrivacyValueAllowAll,
    "contacts": types.InputPrivacyValueAllowContacts,
    "close_friends": types.InputPrivacyValueAllowCloseFriends,
}


def serialize_story(story: Any) -> dict[str, Any]:
    media = getattr(story, "media", None)
    views = getattr(story, "views", None)
    views_count = None
    if views is not None:
        views_count = getattr(views, "views_count", None)
        if views_count is None:
            views_count = getattr(story, "views_count", None)
    caption = getattr(story, "caption", None)
    if isinstance(caption, str) and caption == "":
        caption = None
    return {
        "id": getattr(story, "id", None),
        "date": iso(getattr(story, "date", None)),
        "expire_date": iso(getattr(story, "expire_date", None)),
        "caption": caption if isinstance(caption, str) else None,
        "media": serialize_media(media),
        "pinned": bool(getattr(story, "pinned", False)),
        "public": bool(getattr(story, "public", False)),
        "close_friends": bool(getattr(story, "close_friends", False)),
        "contacts": bool(getattr(story, "contacts", False)),
        "selected_contacts": bool(getattr(story, "selected_contacts", False)),
        "out": bool(getattr(story, "out", False)),
        "edited": bool(getattr(story, "edited", False)),
        "noforwards": bool(getattr(story, "noforwards", False)),
        "views_count": views_count,
        "from_id": peer_id(getattr(story, "from_id", None)),
        "from_name": display_name(getattr(story, "from_id", None)),
    }


def _peer_map(users: list[Any]) -> dict[int, Any]:
    result: dict[int, Any] = {}
    for user in users:
        value = peer_id(user)
        if value is not None:
            result[value] = user
    return result


class StoriesService(BaseService):
    async def list_stories(self, *, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=50)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        result = await client(functions.stories.GetAllStoriesRequest(next=False, hidden=False))
        peer_stories = list(getattr(result, "peer_stories", None) or [])
        total = len(peer_stories)
        page = peer_stories[offset : offset + limit]
        entries: list[dict[str, Any]] = []
        for item in page:
            peer = getattr(item, "peer", None)
            entity = None
            if peer is not None:
                try:
                    entity = await client.get_entity(peer)
                except Exception:
                    entity = None
            if entity is not None:
                peer_data = serialize_user(entity) if "User" in type(entity).__name__ else serialize_chat(entity)
            else:
                peer_data = serialize_peer(peer)
            stories = [
                serialize_story(story)
                for story in (getattr(item, "stories", None) or [])
                if type(story).__name__ not in {"StoryItemDeleted", "StoryItemSkipped"}
            ]
            entries.append(
                {
                    "peer_id": peer_id(peer),
                    "peer": peer_data,
                    "max_read_id": getattr(item, "max_read_id", None),
                    "stories": stories,
                    "count": len(stories),
                }
            )
        has_more = offset + limit < total
        return {
            "stories": entries,
            "count": len(entries),
            "total": total,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def get_user_stories(
        self, *, user: str, limit: int = 50, offset: int = 0
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        entity = await resolve_entity(client, user)
        peer = await resolve_input_peer(client, user)
        result = await client(functions.stories.GetPeerStoriesRequest(peer=peer))
        raw = list(getattr(result, "stories", None) or [])
        total = len(raw)
        page = raw[offset : offset + limit]
        stories = [
            serialize_story(story)
            for story in page
            if type(story).__name__ not in {"StoryItemDeleted", "StoryItemSkipped"}
        ]
        has_more = offset + limit < total
        return {
            "user": serialize_user(entity) if "User" in type(entity).__name__ else serialize_chat(entity),
            "stories": stories,
            "count": len(stories),
            "total": total,
            "max_read_id": getattr(result, "max_read_id", None),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def mark_stories_read(self, *, user: str, max_id: int | None = None) -> dict[str, Any]:
        if max_id is not None and (
            isinstance(max_id, bool) or not isinstance(max_id, int) or max_id <= 0
        ):
            raise ValidationError("شناسه استوری (max_id) باید عدد صحیح مثبت باشد.")
        client = await self._client()
        peer = await resolve_input_peer(client, user)
        if max_id is None:
            result = await client(functions.stories.GetPeerStoriesRequest(peer=peer))
            ids = [
                getattr(story, "id", 0)
                for story in (getattr(result, "stories", None) or [])
                if isinstance(getattr(story, "id", None), int)
            ]
            max_id = max(ids, default=0)
            if max_id <= 0:
                ids_read = getattr(result, "max_read_id", None)
                max_id = ids_read if isinstance(ids_read, int) and ids_read > 0 else 0
            if max_id <= 0:
                raise ValidationError("استوری خوانده‌نشده‌ای برای این کاربر پیدا نشد.")
        await client(functions.stories.ReadStoriesRequest(peer=peer, max_id=max_id))
        return {"user": user, "max_id": max_id, "read": True}

    async def hide_stories(self, *, user: str, hidden: bool = True) -> dict[str, Any]:
        client = await self._client()
        peer = await resolve_input_peer(client, user)
        await client(
            functions.stories.TogglePeerStoriesHiddenRequest(peer=peer, hidden=bool(hidden))
        )
        return {"user": user, "hidden": bool(hidden)}

    async def download_story(
        self,
        *,
        user: str,
        story_id: int,
        filename: str | None = None,
    ) -> dict[str, Any]:
        if isinstance(story_id, bool) or not isinstance(story_id, int) or story_id <= 0:
            raise ValidationError("شناسه استوری باید عدد صحیح مثبت باشد.")
        client = await self._client()
        peer = await resolve_input_peer(client, user)
        result = await client(
            functions.stories.GetStoriesByIDRequest(peer=peer, id=[story_id])
        )
        stories = list(getattr(result, "stories", None) or [])
        story = next(
            (item for item in stories if getattr(item, "id", None) == story_id),
            stories[0] if stories else None,
        )
        if story is None:
            raise MessageNotFoundError(story_id)
        media = getattr(story, "media", None)
        if media is None or type(media).__name__ == "MessageMediaEmpty":
            raise MediaError("این استوری رسانه قابل دانلود ندارد.")

        download_dir = Path(self._manager.settings.download_dir).expanduser().resolve()
        download_dir.mkdir(parents=True, exist_ok=True)
        if filename is not None:
            if not isinstance(filename, str) or not filename.strip():
                raise ValidationError("نام فایل خالی است.")
            candidate = filename.strip()
            if "/" in candidate or "\\" in candidate or candidate in {".", ".."}:
                raise ValidationError(
                    "نام فایل نباید شامل مسیر باشد.",
                    hint="فقط نام فایل را بفرستید؛ نمونه: story.jpg",
                )
            target = download_dir / candidate
            if target.resolve().parent != download_dir:
                raise ValidationError("مسیر فایل باید داخل پوشه دانلود باشد.")
            destination = str(target)
        else:
            destination = str(download_dir) + os.sep

        saved_result = await client.download_media(media, file=destination)
        if not saved_result:
            raise MediaError("دانلود استوری ناموفق بود.")
        saved = Path(saved_result).expanduser().resolve()
        if not saved.exists():
            raise MediaError("فایل دانلودشده پیدا نشد.")
        return {
            "user": user,
            "story_id": story_id,
            "path": str(saved),
            "filename": saved.name,
            "size": saved.stat().st_size,
        }

    async def post_story(
        self,
        *,
        file_path: str,
        caption: str | None = None,
        period: int = 86400,
        privacy: str = "all",
        pinned: bool = False,
        noforwards: bool = True,
    ) -> dict[str, Any]:
        path = Path(file_path).expanduser().resolve()
        if not path.exists() or not path.is_file():
            raise MediaError("فایل پیدا نشد.", hint=f"مسیر بررسی‌شده: {path}")
        if caption is not None and len(caption) > 2048:
            raise ValidationError("کپشن استوری بیشتر از 2048 کاراکتر است.")
        if isinstance(period, bool) or not isinstance(period, int) or not 21600 <= period <= 86400:
            raise ValidationError(
                "مدت نمایش استوری (period) باید بین 21600 تا 86400 ثانیه باشد.",
                hint="نمونه‌ها: 21600 (شش ساعت)، 43200 (دوازده ساعت)، 86400 (بیست‌وچهار ساعت).",
            )
        if privacy not in STORY_PRIVACY:
            raise ValidationError(
                "مقدار privacy نامعتبر است.",
                hint="مقادیر مجاز: all، contacts، close_friends",
            )
        mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        client = await self._client()
        uploaded = await client.upload_file(str(path))
        if mime_type.startswith("image/") and mime_type != "image/gif":
            media: Any = types.InputMediaUploadedPhoto(file=uploaded)
        else:
            media = types.InputMediaUploadedDocument(
                file=uploaded,
                mime_type=mime_type,
                attributes=[types.DocumentAttributeFilename(file_name=path.name)],
            )
        peer = await resolve_input_peer(client, "me")
        result = await client(
            functions.stories.SendStoryRequest(
                peer=peer,
                media=media,
                privacy_rules=[STORY_PRIVACY[privacy]()],
                pinned=bool(pinned) or None,
                noforwards=bool(noforwards) or None,
                caption=caption,
                period=period,
                random_id=secrets.randbits(63),
            )
        )
        story_id = None
        for update in getattr(result, "updates", None) or []:
            story = getattr(update, "story", None)
            if story is not None:
                candidate = story if isinstance(story, int) else getattr(story, "id", None)
                if isinstance(candidate, int):
                    story_id = candidate
                    break
        return {
            "posted": True,
            "file_name": path.name,
            "mime_type": mime_type,
            "caption": caption,
            "period": period,
            "privacy": privacy,
            "pinned": bool(pinned),
            "noforwards": bool(noforwards),
            "story_id": story_id,
        }

    async def list_nearby_users(
        self,
        *,
        latitude: float,
        longitude: float,
        limit: int = 20,
        offset: int = 0,
        online_only: bool = True,
    ) -> dict[str, Any]:
        for name, value, low, high in (
            ("latitude", latitude, -90, 90),
            ("longitude", longitude, -180, 180),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= float(value) <= high:
                raise ValidationError(f"مقدار {name} باید عددی بین {low} تا {high} باشد.")
        limit = validate_limit(limit, maximum=100)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        result = await client(
            functions.contacts.GetLocatedRequest(
                geo_point=types.InputGeoPoint(lat=float(latitude), long=float(longitude))
            )
        )
        located: list[Any] = []
        for update in getattr(result, "updates", None) or []:
            located.extend(list(getattr(update, "peers", None) or []))
        users_by_id = _peer_map(list(getattr(result, "users", None) or []))
        entries: list[dict[str, Any]] = []
        for item in located:
            peer = getattr(item, "peer", None)
            entity = None
            try:
                entity = await client.get_entity(peer)
            except Exception:
                entity = users_by_id.get(peer_id(peer)) if peer is not None else None
            if entity is not None and "User" in type(entity).__name__:
                status = getattr(entity, "status", None)
                is_online = type(status).__name__ == "UserStatusOnline"
                if online_only and not is_online:
                    continue
                user_data: Any = serialize_user(entity)
            else:
                if online_only:
                    continue
                is_online = False
                user_data = serialize_peer(peer)
            entries.append(
                {
                    "peer_id": peer_id(peer),
                    "user": user_data,
                    "is_online": is_online,
                    "distance": getattr(item, "distance", None),
                    "expires": iso(getattr(item, "expires", None)),
                }
            )
        total = len(entries)
        page = entries[offset : offset + limit]
        has_more = offset + limit < total
        return {
            "latitude": float(latitude),
            "longitude": float(longitude),
            "users": page,
            "count": len(page),
            "total": total,
            "online_only": bool(online_only),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }
