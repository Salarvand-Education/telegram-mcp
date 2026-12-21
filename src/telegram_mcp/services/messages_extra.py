"""Extra message features: pinned/global search, read receipts, links, drafts and scheduling."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from telethon import functions, types

from ..errors import MediaError, MessageNotFoundError, ValidationError
from ..serializers import iso, peer_id, serialize_chat, serialize_media, serialize_message, serialize_user
from .base import BaseService
from .common import (
    parse_iso_datetime,
    parse_schedule,
    resolve_entity,
    resolve_input_peer,
    serialize_raw_send,
    validate_limit,
    validate_message_ids,
)
from .messages import _parse_mode


MEDIA_FILTERS: dict[str, Any] = {
    "all": types.InputMessagesFilterEmpty,
    "photo": types.InputMessagesFilterPhotoVideo,
    "video": types.InputMessagesFilterVideo,
    "document": types.InputMessagesFilterDocument,
    "audio": types.InputMessagesFilterMusic,
    "music": types.InputMessagesFilterMusic,
    "voice": types.InputMessagesFilterVoice,
    "round_voice": types.InputMessagesFilterRoundVoice,
    "gif": types.InputMessagesFilterGif,
    "link": types.InputMessagesFilterUrl,
    "url": types.InputMessagesFilterUrl,
    "geo": types.InputMessagesFilterGeo,
    "location": types.InputMessagesFilterGeo,
    "pinned": types.InputMessagesFilterPinned,
    "chat_photos": types.InputMessagesFilterChatPhotos,
}


def _media_filter(media_type: str) -> Any:
    if not isinstance(media_type, str):
        raise ValidationError("نوع رسانه (media_type) نامعتبر است.")
    key = media_type.strip().lower()
    if key not in MEDIA_FILTERS:
        raise ValidationError(
            "نوع رسانه (media_type) نامعتبر است.",
            hint="مقادیر مجاز: " + "، ".join(sorted(MEDIA_FILTERS)),
        )
    return MEDIA_FILTERS[key]()


def _validate_offset(value: int, *, name: str = "offset") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError(f"مقدار {name} باید عدد صحیح نامنفی باشد.")
    return value


def _serialize_draft(draft: Any) -> dict[str, Any]:
    entity = getattr(draft, "entity", None)
    return {
        "chat": serialize_chat(entity) if entity is not None else None,
        "chat_id": peer_id(entity) if entity is not None else None,
        "text": getattr(draft, "text", "") or "",
        "date": iso(getattr(draft, "date", None)),
        "reply_to_message_id": getattr(draft, "reply_to_msg_id", None),
        "link_preview": bool(getattr(draft, "link_preview", True)),
    }


def _extract_topic_id(result: Any) -> int | None:
    for update in getattr(result, "updates", None) or []:
        message = getattr(update, "message", None)
        action = getattr(message, "action", None)
        if action is not None and type(action).__name__.startswith("MessageActionTopic"):
            message_id = getattr(message, "id", None)
            if isinstance(message_id, int):
                return message_id
    return None


class MessagesExtraService(BaseService):
    async def get_pinned_messages(
        self, *, chat: str, limit: int = 20, offset_id: int = 0
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        _validate_offset(offset_id, name="offset_id")
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        entity = await resolve_entity(client, chat)
        result = await client(
            functions.messages.SearchRequest(
                peer=peer,
                q="",
                filter=types.InputMessagesFilterPinned(),
                min_date=None,
                max_date=None,
                offset_id=offset_id,
                add_offset=0,
                limit=limit + 1,
                max_id=0,
                min_id=0,
                hash=0,
            )
        )
        raw = [
            message
            for message in (getattr(result, "messages", None) or [])
            if type(message).__name__ != "MessageEmpty"
        ]
        has_more = len(raw) > limit
        page = raw[:limit]
        serialized = [serialize_message(message, entity) for message in page]
        return {
            "chat": chat,
            "messages": serialized,
            "count": len(serialized),
            "has_more": has_more,
            "next_offset_id": serialized[-1]["id"] if has_more and serialized else None,
        }

    async def search_global_messages(
        self,
        *,
        query: str,
        limit: int = 20,
        offset_rate: int = 0,
        offset_id: int = 0,
        offset_peer: str | None = None,
        min_date: str | None = None,
        max_date: str | None = None,
        folder_id: int | None = None,
        media_type: str = "all",
        only_my_chats: bool = False,
    ) -> dict[str, Any]:
        text = (query or "").strip() if isinstance(query, str) else ""
        if not text:
            raise ValidationError("عبارت جستجوی پیام خالی است.")
        limit = validate_limit(limit, maximum=100)
        filter_obj = _media_filter(media_type)
        if isinstance(offset_rate, bool) or not isinstance(offset_rate, int) or offset_rate < 0:
            raise ValidationError("مقدار offset_rate باید عدد صحیح نامنفی باشد.")
        _validate_offset(offset_id, name="offset_id")
        if folder_id is not None and (isinstance(folder_id, bool) or not isinstance(folder_id, int) or folder_id < 0):
            raise ValidationError("شناسه پوشه نامعتبر است.")
        min_dt = parse_iso_datetime(min_date, field_name="min_date") if min_date else None
        max_dt = parse_iso_datetime(max_date, field_name="max_date") if max_date else None
        if min_dt is not None and max_dt is not None and min_dt > max_dt:
            raise ValidationError("min_date نمی‌تواند بعد از max_date باشد.")

        client = await self._client()
        peer = await resolve_input_peer(client, offset_peer) if offset_peer else types.InputPeerEmpty()
        request = functions.messages.SearchGlobalRequest(
            q=text,
            filter=filter_obj,
            min_date=min_dt,
            max_date=max_dt,
            offset_rate=offset_rate,
            offset_peer=peer,
            offset_id=offset_id,
            limit=limit,
            folder_id=folder_id,
        )
        result = await client(request)
        raw = [
            message
            for message in (getattr(result, "messages", None) or [])
            if type(message).__name__ != "MessageEmpty"
        ]
        if only_my_chats:
            allowed: set[int] = set()
            async for dialog in client.iter_dialogs():
                dialog_id = peer_id(getattr(dialog, "entity", None))
                if dialog_id is not None:
                    allowed.add(dialog_id)
            filtered_raw = []
            for message in raw:
                message_peer = getattr(message, "peer_id", None)
                message_id = peer_id(message_peer) if message_peer is not None else None
                if message_id is None:
                    message_id = getattr(message, "chat_id", None)
                if message_id in allowed:
                    filtered_raw.append(message)
            raw = filtered_raw
        all_count = len(raw)
        page = raw[:limit]
        messages = [
            serialize_message(message, getattr(message, "chat", None)) for message in page
        ]
        next_rate = getattr(result, "next_rate", None)
        has_more = bool(next_rate) or all_count >= limit
        return {
            "query": text,
            "messages": messages,
            "count": len(messages),
            "media_type": media_type.strip().lower(),
            "only_my_chats": bool(only_my_chats),
            "has_more": has_more,
            "next_offset_rate": next_rate if isinstance(next_rate, int) else None,
            "next_offset_id": messages[-1]["id"] if has_more and messages else None,
            "next_offset_peer": offset_peer,
            "folder_id": folder_id,
        }

    async def search_chat_messages(
        self,
        *,
        chat: str,
        query: str | None = None,
        media_type: str = "all",
        min_date: str | None = None,
        max_date: str | None = None,
        from_user: str | None = None,
        limit: int = 20,
        offset_id: int = 0,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        _validate_offset(offset_id, name="offset_id")
        filter_obj = _media_filter(media_type)
        min_dt = parse_iso_datetime(min_date, field_name="min_date") if min_date else None
        max_dt = parse_iso_datetime(max_date, field_name="max_date") if max_date else None
        if min_dt is not None and max_dt is not None and min_dt > max_dt:
            raise ValidationError("min_date نمی‌تواند بعد از max_date باشد.")
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        entity = await resolve_entity(client, chat)
        from_peer = None
        if from_user:
            from_peer = await resolve_input_peer(client, from_user)
        result = await client(
            functions.messages.SearchRequest(
                peer=peer,
                q=(query or "").strip(),
                filter=filter_obj,
                min_date=min_dt,
                max_date=max_dt,
                offset_id=offset_id,
                add_offset=0,
                limit=limit + 1,
                max_id=0,
                min_id=0,
                hash=0,
                from_id=from_peer,
            )
        )
        raw = [
            message
            for message in (getattr(result, "messages", None) or [])
            if type(message).__name__ != "MessageEmpty"
        ]
        has_more = len(raw) > limit
        page = raw[:limit]
        serialized = [serialize_message(message, entity) for message in page]
        return {
            "chat": chat,
            "query": (query or "").strip(),
            "media_type": media_type.strip().lower(),
            "has_from_user": from_peer is not None,
            "messages": serialized,
            "count": len(serialized),
            "has_more": has_more,
            "next_offset_id": serialized[-1]["id"] if has_more and serialized else None,
        }

    async def get_link_preview(self, *, chat: str, message_id: int) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        client = await self._client()
        message = await client.get_messages(chat, ids=message_id)
        if isinstance(message, (list, tuple)):
            message = message[0] if message else None
        if message is None:
            raise MessageNotFoundError(message_id)
        media = getattr(message, "media", None)
        data = serialize_media(media)
        has_preview = bool(data and data.get("type") == "webpage")
        return {
            "chat": chat,
            "message_id": message_id,
            "has_preview": has_preview,
            "preview": data if has_preview else None,
            "message": serialize_message(message) if not has_preview else None,
        }

    async def translate_message(
        self, *, chat: str, message_id: int, to_lang: str
    ) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        if not isinstance(to_lang, str) or not to_lang.strip():
            raise ValidationError("زبان مقصد (to_lang) نمی‌تواند خالی باشد.", hint="نمونه: fa، en، ar")
        target_lang = to_lang.strip()
        if len(target_lang) > 16:
            raise ValidationError("کد زبان مقصد بیش از حد طولانی است.")
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.TranslateTextRequest(
                to_lang=target_lang, peer=peer, id=[message_id]
            )
        )
        pieces = []
        for item in getattr(result, "result", None) or []:
            text = getattr(item, "text", None)
            if isinstance(text, str):
                pieces.append(text)
        translated = "\n".join(pieces)
        return {
            "chat": chat,
            "message_id": message_id,
            "to_lang": target_lang,
            "translated_text": translated,
        }

    async def export_chat_history(
        self,
        *,
        chat: str,
        limit: int = 1000,
        filename: str | None = None,
    ) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 5000:
            raise ValidationError("محدودیت تعداد پیام (limit) باید بین 1 تا 5000 باشد.")
        download_dir = Path(self._manager.settings.download_dir).expanduser().resolve()
        export_dir = download_dir / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        client = await self._client()
        entity = await resolve_entity(client, chat)
        exported_at = datetime.now(timezone.utc)
        if filename is not None:
            if not isinstance(filename, str) or not filename.strip():
                raise ValidationError("نام فایل خروجی خالی است.")
            candidate = filename.strip()
            if "/" in candidate or "\\" in candidate or candidate in {".", ".."}:
                raise ValidationError(
                    "نام فایل نباید شامل مسیر باشد.",
                    hint="فقط نام فایل را بفرستید؛ نمونه: history.json",
                )
            if not candidate.lower().endswith(".json"):
                candidate += ".json"
        else:
            entity_id = getattr(entity, "id", "chat")
            stamp = exported_at.strftime("%Y%m%d-%H%M%S")
            candidate = f"export_{entity_id}_{stamp}.json"
        target = export_dir / candidate
        if target.resolve().parent != export_dir:
            raise ValidationError("مسیر فایل باید داخل پوشه exports باشد.")

        collected: list[dict[str, Any]] = []
        offset_id = 0
        seen_ids: set[int] = set()
        batch_size = min(100, limit)
        while len(collected) < limit:
            batch_limit = min(batch_size, limit - len(collected))
            batch = await client.get_messages(chat, limit=batch_limit, offset_id=offset_id)
            if not batch:
                break
            if not isinstance(batch, (list, tuple)):
                batch = [batch]
            progressed = False
            for message in batch:
                raw_id = getattr(message, "id", None)
                if isinstance(raw_id, int):
                    if raw_id in seen_ids:
                        continue
                    seen_ids.add(raw_id)
                if type(message).__name__ == "MessageEmpty":
                    continue
                collected.append(serialize_message(message, entity))
                if isinstance(raw_id, int) and raw_id > 0:
                    offset_id = raw_id
                progressed = True
                if len(collected) >= limit:
                    break
            if not progressed or len(batch) < batch_limit:
                break

        payload = {
            "chat": serialize_chat(entity),
            "chat_ref": chat,
            "exported_at": exported_at.isoformat(),
            "limit": limit,
            "count": len(collected),
            "messages": collected,
        }
        try:
            target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            raise MediaError("نوشتن فایل خروجی ناموفق بود.") from exc
        return {
            "chat": chat,
            "exported": True,
            "path": str(target.resolve()),
            "filename": target.name,
            "count": len(collected),
            "limit": limit,
            "size": target.stat().st_size,
            "exported_at": exported_at.isoformat(),
        }

    async def get_message_read_participants(
        self,
        *,
        chat: str,
        message_id: int,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        limit = validate_limit(limit, maximum=200)
        offset = _validate_offset(offset)
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.GetMessageReadParticipantsRequest(peer=peer, msg_id=message_id)
        )
        items = list(result or [])
        total = len(items)
        page = items[offset : offset + limit]
        readers: list[dict[str, Any]] = []
        for item in page:
            user_id = getattr(item, "user_id", None)
            entry: dict[str, Any] = {
                "user_id": user_id,
                "date": iso(getattr(item, "date", None)),
            }
            if isinstance(user_id, int):
                try:
                    user = await client.get_entity(user_id)
                except Exception:
                    user = None
                if user is not None:
                    entry["user"] = serialize_user(user)
            readers.append(entry)
        has_more = offset + limit < total
        return {
            "chat": chat,
            "message_id": message_id,
            "readers": readers,
            "count": len(readers),
            "total": total,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def get_message_link(self, *, chat: str, message_id: int) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        client = await self._client()
        entity = await resolve_entity(client, chat)
        name = type(entity).__name__
        username = getattr(entity, "username", None)
        if not username:
            usernames = getattr(entity, "usernames", None) or []
            for item in usernames:
                candidate = getattr(item, "username", None)
                if candidate:
                    username = candidate
                    break
        if username and "User" not in name:
            return {
                "chat": chat,
                "message_id": message_id,
                "link": f"https://t.me/{username}/{message_id}",
                "kind": "public_link",
            }
        if "Channel" in name:
            channel_id = getattr(entity, "id", None)
            return {
                "chat": chat,
                "message_id": message_id,
                "link": f"https://t.me/c/{channel_id}/{message_id}",
                "kind": "private_link",
            }
        if "Chat" in name:
            chat_id = getattr(entity, "id", None)
            return {
                "chat": chat,
                "message_id": message_id,
                "link": f"tg://openmessage?chat_id={chat_id}&message_id={message_id}",
                "kind": "deep_link",
            }
        user_id = getattr(entity, "id", None)
        return {
            "chat": chat,
            "message_id": message_id,
            "link": f"tg://openmessage?user_id={user_id}&message_id={message_id}",
            "kind": "deep_link",
        }

    async def copy_message(
        self,
        *,
        from_chat: str,
        message_id: int,
        to_chat: str,
        caption: str | None = None,
        reply_to: int | None = None,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
        link_preview: bool = True,
    ) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        schedule = parse_schedule(schedule_date)
        mode = _parse_mode(parse_mode)
        client = await self._client()
        source = await client.get_messages(from_chat, ids=message_id)
        if isinstance(source, (list, tuple)):
            source = source[0] if source else None
        if source is None:
            raise MessageNotFoundError(message_id)

        source_media = getattr(source, "media", None)
        media_name = type(source_media).__name__ if source_media is not None else ""
        has_media = source_media is not None and media_name not in {
            "MessageMediaEmpty",
            "MessageMediaWebPage",
        }
        source_text = getattr(source, "message", None)
        if source_text is None:
            source_text = getattr(source, "text", "") or ""
        text = caption if caption is not None else source_text
        if caption is not None and len(caption) > 1024:
            raise ValidationError("کپشن رسانه بیشتر از 1024 کاراکتر است.")

        kwargs: dict[str, Any] = {"silent": bool(silent)}
        if reply_to is not None:
            kwargs["reply_to"] = reply_to
        if schedule is not None:
            kwargs["schedule"] = schedule
        if has_media:
            kwargs["caption"] = text
            kwargs["parse_mode"] = mode
            sent = await client.send_file(to_chat, source_media, **kwargs)
        else:
            if len(text) > 4096:
                raise ValidationError("متن پیام بیشتر از 4096 کاراکتر است.")
            kwargs["parse_mode"] = mode
            kwargs["link_preview"] = bool(link_preview)
            sent = await client.send_message(to_chat, text, **kwargs)
        if isinstance(sent, (list, tuple)):
            sent = sent[0] if sent else None
        return {
            "copied": True,
            "from_chat": from_chat,
            "source_message_id": message_id,
            "to_chat": to_chat,
            "has_media": has_media,
            "scheduled": schedule is not None,
            "message": serialize_message(sent) if sent is not None else None,
        }

    async def forward_messages_bulk(
        self,
        *,
        to_chat: str,
        items: list[dict[str, Any]],
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        if not isinstance(items, list) or not items:
            raise ValidationError("حداقل یک مورد برای فوروارد لازم است.")
        if len(items) > 50:
            raise ValidationError("حداکثر 50 مورد در هر فوروارد گروهی مجاز است.")
        schedule = parse_schedule(schedule_date)
        normalized: list[tuple[str, list[int]]] = []
        for index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                raise ValidationError(f"مورد شماره {index} باید شیء با from_chat و message_ids باشد.")
            from_chat = item.get("from_chat")
            if not isinstance(from_chat, str) or not from_chat.strip():
                raise ValidationError(f"مقدار from_chat در مورد شماره {index} نامعتبر است.")
            try:
                ids = validate_message_ids(item.get("message_ids"))
            except ValidationError as exc:
                raise ValidationError(f"شناسه‌های پیام در مورد شماره {index} نامعتبر است.") from exc
            normalized.append((from_chat.strip(), ids))

        client = await self._client()
        groups: list[dict[str, Any]] = []
        total = 0
        for from_chat, ids in normalized:
            kwargs: dict[str, Any] = {"from_peer": from_chat, "silent": bool(silent)}
            if schedule is not None:
                kwargs["schedule"] = schedule
            result = await client.forward_messages(to_chat, ids, **kwargs)
            messages = list(result or [])
            total += len(messages)
            groups.append(
                {
                    "from_chat": from_chat,
                    "message_ids": ids,
                    "messages": [serialize_message(message) for message in messages],
                    "count": len(messages),
                }
            )
        return {
            "to_chat": to_chat,
            "groups": groups,
            "count": total,
            "scheduled": schedule is not None,
        }

    async def list_drafts(self, *, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        offset = _validate_offset(offset)
        client = await self._client()
        drafts = list(await client.get_drafts() or [])
        total = len(drafts)
        page = drafts[offset : offset + limit]
        items = [_serialize_draft(draft) for draft in page]
        has_more = offset + limit < total
        return {
            "drafts": items,
            "count": len(items),
            "total": total,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def save_draft(
        self,
        *,
        chat: str,
        text: str | None = None,
        reply_to: int | None = None,
        link_preview: bool = True,
    ) -> dict[str, Any]:
        value = (text or "").strip()
        if len(value) > 4096:
            raise ValidationError("متن درفت بیشتر از 4096 کاراکتر است.")
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.SaveDraftRequest(
            peer=peer,
            message=value,
            no_webpage=not bool(link_preview),
            reply_to=types.InputReplyToMessage(reply_to_msg_id=reply_to)
            if reply_to is not None
            else None,
        )
        await client(request)
        return {
            "chat": chat,
            "saved": True,
            "text": value,
            "reply_to_message_id": reply_to,
            "link_preview": bool(link_preview),
        }

    async def clear_draft(self, *, chat: str) -> dict[str, Any]:
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        await client(functions.messages.SaveDraftRequest(peer=peer, message="", no_webpage=True))
        return {"chat": chat, "cleared": True}

    async def clear_all_drafts(self) -> dict[str, Any]:
        client = await self._client()
        result = await client(functions.messages.ClearAllDraftsRequest())
        return {"cleared_all": True, "ok": bool(result) if result is not None else True}

    async def list_scheduled_messages(
        self, *, chat: str, limit: int = 20, offset: int = 0
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        offset = _validate_offset(offset)
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(functions.messages.GetScheduledHistoryRequest(peer=peer, hash=0))
        raw = [
            message
            for message in (getattr(result, "messages", None) or [])
            if type(message).__name__ != "MessageEmpty"
        ]
        total = len(raw)
        page = raw[offset : offset + limit]
        messages = [serialize_message(message) for message in page]
        has_more = offset + limit < total
        return {
            "chat": chat,
            "messages": messages,
            "count": len(messages),
            "total": total,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def delete_scheduled_messages(
        self, *, chat: str, message_ids: list[int] | int
    ) -> dict[str, Any]:
        ids = validate_message_ids(message_ids)
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.DeleteScheduledMessagesRequest(peer=peer, id=ids)
        )
        return {
            "chat": chat,
            "deleted_message_ids": ids,
            "deleted": True,
            "result_type": type(result).__name__ if result is not None else None,
        }

    async def send_scheduled_now(
        self, *, chat: str, message_ids: list[int] | int
    ) -> dict[str, Any]:
        ids = validate_message_ids(message_ids)
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        entity = await resolve_entity(client, chat)
        result = await client(functions.messages.SendScheduledMessagesRequest(peer=peer, id=ids))
        serialized = await serialize_raw_send(
            client, result, entity, chat_ref=chat, scheduled=False
        )
        return {
            "chat": chat,
            "message_ids": ids,
            "sent_now": True,
            "message": serialized,
        }

    async def click_callback_button(
        self,
        *,
        chat: str,
        message_id: int,
        row: int = 0,
        column: int = 0,
        data: str | None = None,
    ) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        if isinstance(row, bool) or not isinstance(row, int) or row < 0:
            raise ValidationError("شماره ردیف دکمه باید عدد صحیح نامنفی باشد.")
        if isinstance(column, bool) or not isinstance(column, int) or column < 0:
            raise ValidationError("شماره ستون دکمه باید عدد صحیح نامنفی باشد.")
        callback_bytes: bytes
        if data is not None:
            if not isinstance(data, str) or data == "":
                raise ValidationError("داده کالبک خالی است.")
            callback_bytes = data.encode("utf-8")
        else:
            client_for_message = await self._client()
            message = await client_for_message.get_messages(chat, ids=message_id)
            if isinstance(message, (list, tuple)):
                message = message[0] if message else None
            if message is None:
                raise MessageNotFoundError(message_id)
            markup = getattr(message, "reply_markup", None)
            rows = list(getattr(markup, "rows", None) or [])
            if not rows:
                raise ValidationError("این پیام دکمه شیشه‌ای ندارد.")
            if row >= len(rows):
                raise ValidationError(
                    f"ردیف {row} وجود ندارد؛ این پیام {len(rows)} ردیف دکمه دارد."
                )
            buttons = list(getattr(rows[row], "buttons", None) or [])
            if column >= len(buttons):
                raise ValidationError(
                    f"ستون {column} وجود ندارد؛ ردیف {row} تعداد {len(buttons)} دکمه دارد."
                )
            button = buttons[column]
            button_type = type(getattr(button, "type", None)).__name__
            if "Url" in button_type or "SwitchInline" in button_type or "WebView" in button_type:
                raise ValidationError(
                    "این دکمه کالبک نیست و فقط لینک یا اکشن دیگری دارد.",
                    hint="دکمه‌های دارای data را انتخاب کنید یا data را مستقیم بفرستید.",
                )
            raw_data = getattr(button, "data", None)
            if raw_data is None:
                raw_data = getattr(getattr(button, "type", None), "data", None)
            if isinstance(raw_data, str):
                raw_data = raw_data.encode("utf-8")
            if not isinstance(raw_data, (bytes, bytearray)) or not raw_data:
                raise ValidationError("دکمه انتخاب‌شده داده کالبک ندارد.")
            callback_bytes = bytes(raw_data)
        if len(callback_bytes) > 64:
            raise ValidationError("داده کالبک بیشتر از 64 بایت است.")

        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.GetBotCallbackAnswerRequest(
                peer=peer, msg_id=message_id, data=callback_bytes
            )
        )
        try:
            data_text = callback_bytes.decode("utf-8")
            data_b64 = None
        except UnicodeDecodeError:
            data_text = None
            data_b64 = base64.b64encode(callback_bytes).decode("ascii")
        answer = getattr(result, "message", None)
        url = getattr(result, "url", None)
        return {
            "chat": chat,
            "message_id": message_id,
            "callback_data": data_text,
            "callback_data_base64": data_b64,
            "answer": answer,
            "url": url,
            "alert": bool(getattr(result, "alert", False)),
            "has_answer": bool(answer or url),
        }
