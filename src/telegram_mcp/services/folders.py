"""Chat folders: list, folder chats/messages and readable archive helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from telethon import functions

from ..errors import ValidationError
from ..serializers import iso, peer_id, serialize_chat, serialize_message
from .base import BaseService
from .chats import ChatsService
from .common import resolve_entity, validate_limit


def _offset(value: int, *, name: str = "offset") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError(f"مقدار {name} باید عدد صحیح نامنفی باشد.")
    return value


def _title_text(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    text = getattr(value, "text", None)
    return text if isinstance(text, str) else None


def serialize_folder(folder: Any) -> dict[str, Any]:
    peers = lambda names: [
        peer_id(peer)
        for name in names
        for peer in (getattr(folder, name, None) or [])
        if peer_id(peer) is not None
    ]
    included = peers(("include_peers",))
    excluded = peers(("exclude_peers",))
    pinned = peers(("pinned_peers",))
    return {
        "id": getattr(folder, "id", None),
        "title": _title_text(getattr(folder, "title", None)),
        "emoticon": getattr(folder, "emoticon", None),
        "kind": type(folder).__name__,
        "pinned_peers": pinned,
        "include_peers": included,
        "exclude_peers": excluded,
        "pinned_peer_ids": pinned,
        "include_peer_ids": included,
        "exclude_peer_ids": excluded,
        "include_contacts": bool(getattr(folder, "contacts", False)),
        "include_non_contacts": bool(getattr(folder, "non_contacts", False)),
        "include_groups": bool(getattr(folder, "groups", False)),
        "include_broadcasts": bool(getattr(folder, "broadcasts", False)),
        "include_bots": bool(getattr(folder, "bots", False)),
        "exclude_muted": bool(getattr(folder, "exclude_muted", False)),
        "exclude_read": bool(getattr(folder, "exclude_read", False)),
        "exclude_archived": bool(getattr(folder, "exclude_archived", False)),
        "pinned_peer_count": len(pinned),
        "include_peer_count": len(included),
        "exclude_peer_count": len(excluded),
    }


class FoldersService(BaseService):
    def __init__(self, manager: Any) -> None:
        super().__init__(manager)
        self._chats = ChatsService(manager)

    async def list_folders(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        offset = _offset(offset)
        client = await self._client()
        result = await client(functions.messages.GetDialogFiltersRequest())
        filters = list(getattr(result, "filters", None) or [])
        total = len(filters)
        page = filters[offset : offset + limit]
        folders = [serialize_folder(item) for item in page]
        has_more = offset + limit < total
        return {
            "folders": folders,
            "count": len(folders),
            "total": total,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def get_folder_chats(
        self,
        *,
        folder_id: int,
        limit: int = 20,
        offset_id: int = 0,
        chat_type: str = "all",
        pinned_only: bool = False,
        unread_only: bool = False,
    ) -> dict[str, Any]:
        if isinstance(folder_id, bool) or not isinstance(folder_id, int) or folder_id < 0:
            raise ValidationError("شناسه پوشه نامعتبر است.")
        result = await self._chats.list_chats(
            chat_type=chat_type,
            archived=None,
            pinned_only=pinned_only,
            unread_only=unread_only,
            limit=limit,
            offset_id=offset_id,
            folder_id=folder_id,
        )
        result["folder_id"] = folder_id
        return result

    async def get_folder_messages(
        self, *, folder_id: int, limit: int = 20, offset: int = 0
    ) -> dict[str, Any]:
        if isinstance(folder_id, bool) or not isinstance(folder_id, int) or folder_id < 0:
            raise ValidationError("شناسه پوشه نامعتبر است.")
        limit = validate_limit(limit, maximum=100)
        offset = _offset(offset)
        client = await self._client()
        collected: list[tuple[Any, Any]] = []
        async for dialog in client.iter_dialogs(folder=folder_id):
            message = getattr(dialog, "message", None)
            if message is not None:
                collected.append((message, getattr(dialog, "entity", None)))
            if len(collected) >= 500:
                break
        collected.sort(
            key=lambda pair: getattr(pair[0], "date", None)
            or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        total = len(collected)
        page = collected[offset : offset + limit]
        messages = [
            {**serialize_message(message, entity), "folder_id": folder_id}
            for message, entity in page
        ]
        has_more = offset + limit < total
        return {
            "folder_id": folder_id,
            "messages": messages,
            "count": len(messages),
            "total": total,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def unarchive_chat(self, *, chat: str) -> dict[str, Any]:
        return await self._chats.archive_chat(chat=chat, archived=False)
