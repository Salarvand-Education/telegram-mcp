"""Stickers, saved GIFs, emoji and available reactions."""

from __future__ import annotations

import base64
import binascii
import secrets
from typing import Any

from telethon import functions, types

from ..errors import ValidationError
from ..serializers import serialize_document, serialize_message, serialize_sticker_set
from .base import BaseService
from .common import (
    parse_schedule,
    resolve_entity,
    resolve_input_peer,
    serialize_raw_send,
    validate_limit,
    validate_message_ids,
)

EMOJI_CATEGORIES: dict[str, list[str]] = {
    "smileys": ["😀", "😁", "😂", "🤣", "😊", "😍", "😘", "😎", "🤩", "🥳", "😢", "😭", "😡", "🤔", "🙃", "😴"],
    "gestures": ["👍", "👎", "👏", "🙌", "🤝", "🙏", "👌", "✌️", "🤞", "💪", "👋", "🫶", "👀", "🤙"],
    "hearts": ["❤️", "🧡", "💛", "💚", "💙", "💜", "🖤", "🤍", "💔", "💖", "💯", "💢"],
    "animals": ["🐶", "🐱", "🦊", "🐻", "🐼", "🐨", "🦁", "🐯", "🐮", "🐷", "🐸", "🐵", "🦄", "🐝", "🦋", "🐢"],
    "food": ["🍎", "🍊", "🍋", "🍉", "🍇", "🍓", "🍒", "🍕", "🍔", "🍟", "🌮", "🍩", "🍪", "🎂", "☕", "🍵"],
    "activities": ["⚽", "🏀", "🎾", "🏐", "🏓", "🏸", "🎯", "🎮", "🎲", "🎸", "🎧", "🎬", "🏆", "🥇", "🎉", "🎁"],
    "travel": ["🚗", "🚕", "🚌", "🚲", "✈️", "🚀", "🚁", "🚢", "🏠", "🏢", "🏖️", "🏔️", "🗺️", "🌍", "🌙", "⭐"],
    "objects": ["📱", "💻", "⌚", "📷", "🎥", "📚", "📝", "✏️", "💡", "🔑", "🔒", "🔔", "📌", "📎", "💰", "🧠"],
    "symbols": ["✅", "❌", "⚠️", "❓", "❗", "♻️", "🔴", "🟠", "🟡", "🟢", "🔵", "🟣", "⚫", "⚪", "🔺", "🔻"],
    "flags": ["🇮🇷", "🇺🇸", "🇬🇧", "🇩🇪", "🇫🇷", "🇹🇷", "🇦🇪", "🇯🇵", "🇨🇳", "🇷🇺", "🇮🇳", "🇨🇦", "🇦🇺", "🇧🇷"],
}


def _decode_file_reference(value: str | None) -> bytes:
    if value is None or value == "":
        return b""
    try:
        return base64.b64decode(value.encode("ascii"), validate=True)
    except (binascii.Error, ValueError, UnicodeEncodeError) as exc:
        raise ValidationError("مقدار file_reference باید Base64 معتبر باشد.") from exc


def _document_ids(value: str | int, *, name: str) -> int:
    try:
        doc_id = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"مقدار {name} باید عدد صحیح باشد.") from exc
    return doc_id


def _reply_header(reply_to: int | None) -> Any:
    if reply_to is None:
        return None
    return types.InputReplyToMessage(reply_to_msg_id=reply_to)


class StickersService(BaseService):
    async def list_sticker_sets(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        result = await client(functions.messages.GetAllStickersRequest(hash=0))
        matched = list(getattr(result, "sets", None) or [])
        has_more = len(matched) > offset + limit
        sets = matched[offset : offset + limit]
        return {
            "sticker_sets": [serialize_sticker_set(item) for item in sets],
            "count": len(sets),
            "total": len(matched),
            "offset": offset,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def list_stickers(
        self, *, set_name: str, limit: int = 50, offset: int = 0
    ) -> dict[str, Any]:
        clean_name = (set_name or "").strip().lstrip("@")
        if not clean_name:
            raise ValidationError("نام کوتاه استیکرست (set_name) خالی است.")
        limit = validate_limit(limit, maximum=100)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        result = await client(
            functions.messages.GetStickerSetRequest(
                stickerset=types.InputStickerSetShortName(short_name=clean_name), hash=0
            )
        )
        sticker_set = getattr(result, "set", None)
        documents = list(getattr(result, "documents", None) or [])
        emoji_map: dict[int, list[str]] = {}
        for pack in getattr(result, "packs", None) or []:
            emoticon = getattr(pack, "emoticon", None)
            if not emoticon:
                continue
            for doc_id in getattr(pack, "documents", None) or []:
                emoji_map.setdefault(doc_id, []).append(emoticon)

        page = documents[offset : offset + limit]
        stickers = []
        for document in page:
            doc_id = getattr(document, "id", None)
            serialized = serialize_document(document, emoji=emoji_map.get(doc_id, []))
            if serialized is not None:
                stickers.append(serialized)
        return {
            "set": serialize_sticker_set(sticker_set)
            if sticker_set is not None
            else {"short_name": clean_name},
            "stickers": stickers,
            "count": len(stickers),
            "total": len(documents),
            "offset": offset,
            "has_more": offset + limit < len(documents),
            "next_offset": offset + limit if offset + limit < len(documents) else None,
        }

    async def _send_document(
        self,
        *,
        chat: str,
        document: types.InputDocument,
        caption: str = "",
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        schedule = parse_schedule(schedule_date)
        client = await self._client()
        entity = await resolve_entity(client, chat)
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.SendMediaRequest(
            peer=peer,
            media=types.InputMediaDocument(id=document),
            message=caption,
            silent=bool(silent) or None,
            reply_to=_reply_header(reply_to),
            random_id=secrets.randbits(63),
            schedule_date=schedule,
        )
        result = await client(request)
        message = await serialize_raw_send(
            client, result, entity, chat_ref=chat, scheduled=schedule is not None
        )
        return {"scheduled": schedule is not None, "message": message}

    async def send_sticker(
        self,
        *,
        chat: str,
        sticker_id: str,
        access_hash: str,
        file_reference: str | None = None,
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        doc_id = _document_ids(sticker_id, name="sticker_id")
        hash_value = _document_ids(access_hash, name="access_hash")
        ref = _decode_file_reference(file_reference)
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        document = types.InputDocument(id=doc_id, access_hash=hash_value, file_reference=ref)
        return await self._send_document(
            chat=chat,
            document=document,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    async def list_saved_gifs(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        result = await client(functions.messages.GetSavedGifsRequest(hash=0))
        matched = list(getattr(result, "gifs", None) or [])
        has_more = len(matched) > offset + limit
        gifs = matched[offset : offset + limit]
        items = []
        for document in gifs:
            serialized = serialize_document(document)
            if serialized is not None:
                serialized["kind"] = "gif"
                items.append(serialized)
        return {
            "gifs": items,
            "count": len(items),
            "total": len(matched),
            "offset": offset,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def send_gif(
        self,
        *,
        chat: str,
        document_id: str,
        access_hash: str,
        file_reference: str | None = None,
        caption: str | None = None,
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        doc_id = _document_ids(document_id, name="document_id")
        hash_value = _document_ids(access_hash, name="access_hash")
        ref = _decode_file_reference(file_reference)
        if caption is not None and len(caption) > 1024:
            raise ValidationError("کپشن گیف بیشتر از 1024 کاراکتر است.")
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        document = types.InputDocument(id=doc_id, access_hash=hash_value, file_reference=ref)
        return await self._send_document(
            chat=chat,
            document=document,
            caption=caption or "",
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    async def list_available_reactions(self, *, limit: int = 100, offset: int = 0) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=200)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        result = await client(functions.messages.GetAvailableReactionsRequest(hash=0))
        matched = list(getattr(result, "reactions", None) or [])
        has_more = len(matched) > offset + limit
        reactions = matched[offset : offset + limit]
        return {
            "reactions": [
                {
                    "emoji": getattr(item, "reaction", None),
                    "title": getattr(item, "title", None),
                    "is_active": not bool(getattr(item, "inactive", False)),
                    "is_premium": bool(getattr(item, "premium", False)),
                }
                for item in reactions
            ],
            "count": len(reactions),
            "total": len(matched),
            "offset": offset,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def list_emojis(self, *, category: str | None = None) -> dict[str, Any]:
        if category is not None and category not in EMOJI_CATEGORIES:
            raise ValidationError(
                "دسته ایموجی نامعتبر است.",
                hint="دسته‌های مجاز: " + "، ".join(EMOJI_CATEGORIES.keys()),
            )
        if category is None:
            emojis = {name: list(values) for name, values in EMOJI_CATEGORIES.items()}
            return {
                "category": "all",
                "categories": list(EMOJI_CATEGORIES.keys()),
                "emojis": emojis,
                "count": sum(len(values) for values in emojis.values()),
            }
        values = list(EMOJI_CATEGORIES[category])
        return {
            "category": category,
            "categories": list(EMOJI_CATEGORIES.keys()),
            "emojis": {category: values},
            "count": len(values),
        }

    async def send_emojis(
        self,
        *,
        chat: str,
        emoji: str,
        repeat: int = 1,
        reply_to: int | None = None,
        schedule_date: str | None = None,
    ) -> dict[str, Any]:
        if not isinstance(emoji, str) or not emoji.strip():
            raise ValidationError("ایموجی نمی‌تواند خالی باشد.")
        if len(emoji) > 64:
            raise ValidationError("متن ایموجی بیش از 64 کاراکتر است.")
        if isinstance(repeat, bool) or not isinstance(repeat, int) or not 1 <= repeat <= 10:
            raise ValidationError("تعداد تکرار ایموجی باید بین 1 تا 10 باشد.")
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        schedule = parse_schedule(schedule_date)
        text = emoji.strip() * repeat
        client = await self._client()
        kwargs: dict[str, Any] = {"parse_mode": ()}
        if reply_to is not None:
            kwargs["reply_to"] = reply_to
        if schedule is not None:
            kwargs["schedule"] = schedule
        message = await client.send_message(chat, text, **kwargs)
        return {
            "message": serialize_message(message),
            "text": text,
            "scheduled": schedule is not None,
        }
