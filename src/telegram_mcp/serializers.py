"""Convert Telethon objects into clean, JSON-serializable dictionaries."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from typing import Any

from telethon import utils
from telethon.tl import types


def iso(value: Any) -> str | None:
    """Return an ISO-8601 UTC timestamp for a datetime-like value."""

    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    return getattr(obj, name, default)


def _int_or_none(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value != "" else None


def file_reference_b64(value: Any) -> str | None:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return base64.b64encode(bytes(value)).decode("ascii")
    return None


def peer_id(peer: Any) -> int | None:
    """Return the marked peer ID (e.g. -100...) for a Peer or entity."""

    if peer is None:
        return None
    try:
        return utils.get_peer_id(peer)
    except Exception:
        value = getattr(peer, "id", None)
        if isinstance(value, int):
            return value
        value = getattr(peer, "user_id", None)
        if isinstance(value, int):
            return value
        value = getattr(peer, "channel_id", None)
        if isinstance(value, int):
            return -1000000000000 - value
        value = getattr(peer, "chat_id", None)
        if isinstance(value, int):
            return -value
    return None


def serialize_peer(peer: Any) -> dict[str, Any] | None:
    if peer is None:
        return None
    name = type(peer).__name__
    if "User" in name:
        kind = "user"
    elif "Channel" in name:
        kind = "channel"
    elif "Chat" in name:
        kind = "chat"
    else:
        kind = "unknown"
    return {"id": peer_id(peer), "type": kind}


def display_name(entity: Any) -> str | None:
    if entity is None:
        return None
    try:
        name = utils.get_display_name(entity)
        if name:
            return name
    except Exception:
        pass
    title = getattr(entity, "title", None)
    if isinstance(title, str) and title:
        return title
    first = getattr(entity, "first_name", None) or ""
    last = getattr(entity, "last_name", None) or ""
    full = f"{first} {last}".strip()
    username = getattr(entity, "username", None)
    return full or username or None


def _usernames(entity: Any) -> list[str]:
    result: list[str] = []
    for item in getattr(entity, "usernames", None) or []:
        username = getattr(item, "username", None)
        if username and username not in result:
            result.append(username)
    single = getattr(entity, "username", None)
    if single and single not in result:
        result.insert(0, single)
    return result


def _serialize_status(status: Any) -> dict[str, Any] | None:
    if status is None:
        return None
    name = type(status).__name__
    if name == "UserStatusOnline":
        return {"type": "online", "expires": iso(getattr(status, "expires", None))}
    if name == "UserStatusOffline":
        return {"type": "offline", "was_online": iso(getattr(status, "was_online", None))}
    if name == "UserStatusRecently":
        return {"type": "recently"}
    if name == "UserStatusLastWeek":
        return {"type": "last_week"}
    if name == "UserStatusLastMonth":
        return {"type": "last_month"}
    if name == "UserStatusEmpty":
        return {"type": "hidden"}
    return {"type": name}


def serialize_user(user: Any, full_user: Any = None) -> dict[str, Any]:
    """Serialize a User entity, optionally enriched with UserFull."""

    data: dict[str, Any] = {
        "id": _int_or_none(_get(user, "id")),
        "type": "private",
        "first_name": _str_or_none(_get(user, "first_name")),
        "last_name": _str_or_none(_get(user, "last_name")),
        "name": display_name(user),
        "username": _str_or_none(_get(user, "username")),
        "usernames": _usernames(user),
        "phone": _str_or_none(_get(user, "phone")),
        "is_self": bool(_get(user, "is_self", False)),
        "is_bot": bool(_get(user, "bot", False)),
        "is_verified": bool(_get(user, "verified", False)),
        "is_premium": bool(_get(user, "premium", False)),
        "is_deleted": bool(_get(user, "deleted", False)),
        "is_scam": bool(_get(user, "scam", False)),
        "is_fake": bool(_get(user, "fake", False)),
        "is_restricted": bool(_get(user, "restricted", False)),
        "is_contact": bool(_get(user, "contact", False)),
        "is_mutual_contact": bool(_get(user, "mutual_contact", False)),
        "lang_code": _str_or_none(_get(user, "lang_code")),
        "has_photo": bool(_get(user, "photo", None)),
        "status": _serialize_status(_get(user, "status")),
    }
    if full_user is not None:
        data.update(
            {
                "about": _str_or_none(_get(full_user, "about")),
                "common_chats_count": _int_or_none(_get(full_user, "common_chats_count")),
                "phone_calls_available": getattr(full_user, "phone_calls_available", None),
                "phone_calls_private": getattr(full_user, "phone_calls_private", None),
                "blocked": getattr(full_user, "blocked", None),
                "can_pin_message": getattr(full_user, "can_pin_message", None),
            }
        )
    return data


def serialize_admin_rights(rights: Any) -> dict[str, bool] | None:
    if rights is None:
        return None
    result: dict[str, bool] = {}
    for field in (
        "change_info",
        "post_messages",
        "edit_messages",
        "delete_messages",
        "ban_users",
        "invite_users",
        "pin_messages",
        "add_admins",
        "anonymous",
        "manage_call",
        "other",
        "manage_topics",
    ):
        value = getattr(rights, field, None)
        if value is not None:
            result[field] = bool(value)
    return result


def serialize_chat(entity: Any, full: Any = None) -> dict[str, Any]:
    """Serialize a User, Chat or Channel entity as a chat object."""

    if isinstance(entity, types.User):
        full_user = _get(full, "full_user", None)
        richer_user = _get(full_user, "user", None) if full_user is not None else None
        source = richer_user if isinstance(richer_user, types.User) else entity
        data = serialize_user(source, full_user)
        data["type"] = "private"
        return data

    name = type(entity).__name__
    if isinstance(entity, types.Chat) or name in {"Chat", "ChatForbidden", "FakeChat"}:
        kind = "group"
    elif isinstance(entity, (types.Channel, types.ChannelForbidden)) or "Channel" in name:
        kind = "channel" if getattr(entity, "broadcast", False) else "supergroup"
        if name.endswith("Forbidden"):
            kind = "channel"
    else:
        kind = "unknown"

    data: dict[str, Any] = {
        "id": _int_or_none(_get(entity, "id")),
        "type": kind,
        "title": _str_or_none(_get(entity, "title")),
        "name": display_name(entity),
        "username": _str_or_none(_get(entity, "username")),
        "usernames": _usernames(entity),
        "about": _str_or_none(_get(entity, "about")),
        "participants_count": _int_or_none(_get(entity, "participants_count")),
        "date": iso(_get(entity, "date")),
        "creator": getattr(entity, "creator", None),
        "left": getattr(entity, "left", None),
        "is_verified": bool(_get(entity, "verified", False)),
        "is_scam": bool(_get(entity, "scam", False)),
        "is_fake": bool(_get(entity, "fake", False)),
        "is_restricted": bool(_get(entity, "restricted", False)),
        "is_broadcast": bool(_get(entity, "broadcast", False)),
        "is_megagroup": bool(_get(entity, "megagroup", False)),
        "is_forum": bool(_get(entity, "forum", False)),
        "is_gigagroup": bool(_get(entity, "gigagroup", False)),
        "has_photo": bool(_get(entity, "photo", None)),
        "admin_rights": serialize_admin_rights(_get(entity, "admin_rights")),
    }
    access_hash = _get(entity, "access_hash")
    if isinstance(access_hash, int):
        data["access_hash"] = str(access_hash)

    full_chat = _get(full, "full_chat", None)
    if full_chat is not None:
        about = _str_or_none(_get(full_chat, "about"))
        if about:
            data["about"] = about
        for field in (
            "participants_count",
            "linked_chat_id",
            "slowmode_seconds",
            "slowmode_next_send_date",
            "pinned_msg_id",
            "available_min_id",
            "migrated_from_chat_id",
            "migrated_from_max_id",
            "can_set_username",
            "can_set_stickers",
            "hidden_prehistory",
            "can_view_participants",
            "can_set_location",
            "has_scheduled",
            "join_to_send",
            "join_request",
        ):
            value = getattr(full_chat, field, None)
            if isinstance(value, datetime):
                value = iso(value)
            if value is not None:
                data[field] = value
        participants = getattr(full_chat, "participants", None)
        if participants is not None:
            count = getattr(participants, "count", None)
            if isinstance(count, int):
                data["participants_count"] = count
            elif isinstance(participants, list):
                data.setdefault("participants_count", len(participants))

    full_user = _get(full, "full_user", None)
    if full_user is not None:
        user = _get(full_user, "user", None)
        if user is not None:
            data["phone"] = _str_or_none(_get(user, "phone")) or data.get("phone")
        data["about"] = _str_or_none(_get(full_user, "about"))
        data["common_chats_count"] = _int_or_none(_get(full_user, "common_chats_count"))

    return data


def serialize_photo(photo: Any) -> dict[str, Any] | None:
    if photo is None:
        return None
    if not hasattr(photo, "sizes") and not hasattr(photo, "id"):
        return None
    sizes = []
    for size in getattr(photo, "sizes", None) or []:
        sizes.append(
            {
                "type": type(size).__name__,
                "width": _int_or_none(_get(size, "w")),
                "height": _int_or_none(_get(size, "h")),
                "size": _int_or_none(_get(size, "size")),
            }
        )
    return {
        "id": str(_get(photo, "id")) if _get(photo, "id") is not None else None,
        "access_hash": str(_get(photo, "access_hash"))
        if _get(photo, "access_hash") is not None
        else None,
        "file_reference": file_reference_b64(_get(photo, "file_reference")),
        "dc_id": _int_or_none(_get(photo, "dc_id")),
        "date": iso(_get(photo, "date")),
        "sizes": sizes,
    }


def serialize_document(document: Any, *, emoji: list[str] | None = None) -> dict[str, Any] | None:
    if document is None or not hasattr(document, "mime_type"):
        return None

    attrs = list(getattr(document, "attributes", None) or [])
    attr_names = {type(attr).__name__ for attr in attrs}

    def attr(name: str) -> Any:
        for item in attrs:
            if type(item).__name__ == name:
                return item
        return None

    file_name = None
    width = None
    height = None
    duration = None
    title = None
    performer = None
    voice = False
    round_message = False
    supports_streaming = False
    sticker_alt = None

    filename_attr = attr("DocumentAttributeFilename")
    if filename_attr is not None:
        file_name = _str_or_none(getattr(filename_attr, "file_name", None))
    video_attr = attr("DocumentAttributeVideo")
    if video_attr is not None:
        width = _int_or_none(getattr(video_attr, "w", None))
        height = _int_or_none(getattr(video_attr, "h", None))
        duration = getattr(video_attr, "duration", None)
        round_message = bool(getattr(video_attr, "round_message", False))
        supports_streaming = bool(getattr(video_attr, "supports_streaming", False))
    audio_attr = attr("DocumentAttributeAudio")
    if audio_attr is not None:
        duration = getattr(audio_attr, "duration", None)
        title = _str_or_none(getattr(audio_attr, "title", None))
        performer = _str_or_none(getattr(audio_attr, "performer", None))
        voice = bool(getattr(audio_attr, "voice", False))
    sticker_attr = attr("DocumentAttributeSticker")
    if sticker_attr is not None:
        sticker_alt = _str_or_none(getattr(sticker_attr, "alt", None))
    image_attr = attr("DocumentAttributeImageSize")
    if image_attr is not None and width is None:
        width = _int_or_none(getattr(image_attr, "w", None))
        height = _int_or_none(getattr(image_attr, "h", None))

    is_animated = "DocumentAttributeAnimated" in attr_names
    mime = _str_or_none(getattr(document, "mime_type", None))
    if "DocumentAttributeSticker" in attr_names:
        kind = "sticker"
    elif is_animated or mime == "image/gif":
        kind = "gif"
    elif voice:
        kind = "voice"
    elif round_message:
        kind = "video_note"
    elif video_attr is not None or (mime or "").startswith("video/"):
        kind = "video"
    elif audio_attr is not None or (mime or "").startswith("audio/"):
        kind = "audio"
    else:
        kind = "file"

    return {
        "kind": kind,
        "id": str(_get(document, "id")) if _get(document, "id") is not None else None,
        "access_hash": str(_get(document, "access_hash"))
        if _get(document, "access_hash") is not None
        else None,
        "file_reference": file_reference_b64(_get(document, "file_reference")),
        "mime_type": mime,
        "size": _int_or_none(_get(document, "size")),
        "dc_id": _int_or_none(_get(document, "dc_id")),
        "date": iso(_get(document, "date")),
        "file_name": file_name,
        "width": width,
        "height": height,
        "duration": duration,
        "title": title,
        "performer": performer,
        "voice": voice,
        "round_message": round_message,
        "supports_streaming": supports_streaming,
        "is_animated": is_animated,
        "sticker_alt": sticker_alt,
        "emoji": emoji or ([sticker_alt] if sticker_alt else []),
    }


def _text_value(value: Any) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    text = getattr(value, "text", None)
    return text if isinstance(text, str) else str(value)


def _option_index(option: Any, fallback: int | None = None) -> int | None:
    if isinstance(option, (bytes, bytearray)) and option:
        return int(option[0])
    if isinstance(option, int) and not isinstance(option, bool):
        return option
    return fallback


def serialize_poll(poll: Any, results: Any = None, correct_answers: Any = None) -> dict[str, Any] | None:
    if poll is None:
        return None
    answers = []
    for index, answer in enumerate(getattr(poll, "answers", None) or []):
        answers.append(
            {
                "index": _option_index(getattr(answer, "option", None), index),
                "text": _text_value(getattr(answer, "text", "")),
                "voters": None,
                "chosen": False,
            }
        )
    by_index = {item["index"]: item for item in answers}

    total_voters = None
    if results is not None:
        total_voters = _int_or_none(getattr(results, "total_voters", None))
        for index, item in enumerate(getattr(results, "results", None) or []):
            option_index = _option_index(getattr(item, "option", None), index)
            target = by_index.get(option_index)
            if target is not None:
                target["voters"] = _int_or_none(getattr(item, "voters", None))
                target["chosen"] = bool(getattr(item, "chosen", False))

    correct_indices: list[int] = []
    for item in correct_answers or []:
        index = _option_index(item)
        if index is not None:
            correct_indices.append(index)

    return {
        "id": str(getattr(poll, "id", "")) if getattr(poll, "id", None) is not None else None,
        "question": _text_value(getattr(poll, "question", "")),
        "answers": answers,
        "total_voters": total_voters,
        "is_closed": bool(getattr(poll, "closed", False)),
        "is_anonymous": not bool(getattr(poll, "public_voters", False)),
        "allows_multiple_answers": bool(getattr(poll, "multiple_choice", False)),
        "is_quiz": bool(getattr(poll, "quiz", False)),
        "correct_option_indices": correct_indices,
    }


def serialize_media(media: Any) -> dict[str, Any] | None:
    if media is None:
        return None
    name = type(media).__name__
    if name == "MessageMediaEmpty":
        return None
    if name == "MessageMediaPhoto":
        return {"type": "photo", "photo": serialize_photo(getattr(media, "photo", None))}
    if name == "MessageMediaDocument":
        document = getattr(media, "document", None)
        doc = serialize_document(document)
        if doc is None:
            return {"type": "document", "document": None, "unsupported": True}
        return {"type": "document", "kind": doc["kind"], "document": doc}
    if name == "MessageMediaWebPage":
        page = getattr(media, "webpage", None)
        return {
            "type": "webpage",
            "url": _str_or_none(getattr(page, "url", None)),
            "display_url": _str_or_none(getattr(page, "display_url", None)),
            "title": _str_or_none(getattr(page, "title", None)),
            "description": _str_or_none(getattr(page, "description", None)),
            "site_name": _str_or_none(getattr(page, "site_name", None)),
        }
    if name == "MessageMediaPoll":
        return {
            "type": "poll",
            "poll": serialize_poll(
                getattr(media, "poll", None),
                getattr(media, "results", None),
                getattr(media, "correct_answers", None),
            ),
        }
    if name in {"MessageMediaGeo", "MessageMediaGeoLive"}:
        geo = getattr(media, "geo", None)
        point = getattr(geo, "lat", None), getattr(geo, "long", None)
        result: dict[str, Any] = {
            "type": "geo" if name == "MessageMediaGeo" else "geo_live",
            "latitude": point[0],
            "longitude": point[1],
        }
        if name == "MessageMediaGeoLive":
            result["period"] = _int_or_none(getattr(media, "period", None))
            result["heading"] = _int_or_none(getattr(media, "heading", None))
        return result
    if name == "MessageMediaContact":
        return {
            "type": "contact",
            "phone_number": _str_or_none(getattr(media, "phone_number", None)),
            "first_name": _str_or_none(getattr(media, "first_name", None)),
            "last_name": _str_or_none(getattr(media, "last_name", None)),
            "user_id": _int_or_none(getattr(media, "user_id", None)),
            "vcard": _str_or_none(getattr(media, "vcard", None)),
        }
    if name == "MessageMediaDice":
        return {
            "type": "dice",
            "emoticon": _str_or_none(getattr(media, "emoticon", None)),
            "value": _int_or_none(getattr(media, "value", None)),
        }
    if name == "MessageMediaVenue":
        return {
            "type": "venue",
            "title": _str_or_none(getattr(media, "title", None)),
            "address": _str_or_none(getattr(media, "address", None)),
            "provider": _str_or_none(getattr(media, "provider", None)),
            "venue_id": _str_or_none(getattr(media, "venue_id", None)),
        }
    if name == "MessageMediaUnsupported":
        return {"type": "unsupported"}
    return {"type": "other", "media_type": name}


def serialize_keyboard(markup: Any) -> list[list[dict[str, Any]]]:
    """Serialize inline or reply keyboard rows."""

    if markup is None:
        return []
    rows_out: list[list[dict[str, Any]]] = []
    for row in getattr(markup, "rows", None) or []:
        buttons_out: list[dict[str, Any]] = []
        for button in getattr(row, "buttons", None) or []:
            type_obj = getattr(button, "type", None)
            button_type = type(type_obj).__name__ if type_obj is not None else "text"
            url = _str_or_none(getattr(button, "url", None)) or _str_or_none(
                getattr(type_obj, "url", None)
            )
            raw_data = getattr(button, "data", None)
            if raw_data is None:
                raw_data = getattr(type_obj, "data", None)
            data: str | None
            if isinstance(raw_data, (bytes, bytearray)):
                data = bytes(raw_data).decode("utf-8", errors="replace")
            else:
                data = _str_or_none(raw_data)
            item: dict[str, Any] = {
                "text": _text_value(getattr(button, "text", "")),
                "type": button_type,
            }
            if url:
                item["url"] = url
            if data is not None:
                item["data"] = data
            buttons_out.append(item)
        if buttons_out:
            rows_out.append(buttons_out)
    return rows_out


def serialize_reactions(reactions: Any) -> list[dict[str, Any]]:
    if reactions is None:
        return []
    result: list[dict[str, Any]] = []
    for item in getattr(reactions, "results", None) or []:
        reaction = getattr(item, "reaction", None)
        reaction_name = type(reaction).__name__
        emoji = _str_or_none(getattr(reaction, "emoticon", None))
        entry: dict[str, Any] = {
            "emoji": emoji,
            "count": _int_or_none(getattr(item, "count", None)) or 0,
            "chosen": getattr(item, "chosen_order", None) is not None,
            "type": reaction_name,
        }
        document_id = getattr(reaction, "document_id", None)
        if document_id is not None:
            entry["custom_emoji_id"] = str(document_id)
        result.append(entry)
    return result


def serialize_message(message: Any, chat: Any = None) -> dict[str, Any]:
    """Serialize a Telethon Message (or compatible fake) into clean JSON."""

    outgoing = bool(getattr(message, "out", False))
    sender = getattr(message, "sender", None)
    if isinstance(sender, (types.User, types.Chat, types.Channel)):
        sender_data = serialize_chat(sender)
    elif sender is not None:
        sender_data = {
            "id": _int_or_none(getattr(sender, "id", None)),
            "name": display_name(sender),
            "username": _str_or_none(getattr(sender, "username", None)),
        }
    else:
        sender_data = None

    raw_chat_id = getattr(message, "chat_id", None)
    if not isinstance(raw_chat_id, int):
        raw_chat_id = peer_id(getattr(message, "peer_id", None))
    raw_sender_id = getattr(message, "sender_id", None)
    if not isinstance(raw_sender_id, int):
        raw_sender_id = peer_id(getattr(message, "from_id", None))

    if hasattr(message, "is_read") and not callable(getattr(message, "is_read")):
        is_read: bool | None = bool(getattr(message, "is_read"))
    else:
        # Telegram stores read state per dialog, not per incoming message.
        # Outgoing read state can be fetched with get_outbox_read_date.
        is_read = True if not outgoing else None

    reply = getattr(message, "reply_to", None)
    reply_id = getattr(message, "reply_to_msg_id", None)
    reply_top_id = None
    quote_text = None
    if reply is not None and not isinstance(reply, int):
        reply_id = getattr(reply, "reply_to_msg_id", reply_id)
        reply_top_id = getattr(reply, "reply_to_top_id", None)
        quote_text = _str_or_none(getattr(reply, "quote_text", None))
    elif isinstance(reply, int):
        reply_id = reply

    fwd = getattr(message, "fwd_from", None)
    forward_data = None
    if fwd is not None:
        from_peer = getattr(fwd, "from_id", None)
        forward_data = {
            "from_id": peer_id(from_peer) if from_peer is not None else None,
            "from_name": _str_or_none(getattr(fwd, "from_name", None)),
            "channel_post": _int_or_none(getattr(fwd, "channel_post", None)),
            "post_author": _str_or_none(getattr(fwd, "post_author", None)),
            "date": iso(getattr(fwd, "date", None)),
            "saved_from_peer_id": peer_id(getattr(fwd, "saved_from_peer", None)),
            "saved_from_msg_id": _int_or_none(getattr(fwd, "saved_from_msg_id", None)),
        }

    media = serialize_media(getattr(message, "media", None))
    replies = getattr(message, "replies", None)
    replies_count = _int_or_none(getattr(replies, "replies", None))
    if replies_count is None:
        replies_count = _int_or_none(getattr(message, "replies_count", None))

    text = getattr(message, "message", None)
    if text is None:
        text = getattr(message, "text", None)
    if text is None:
        text = ""

    grouped_id = getattr(message, "grouped_id", None)
    button_rows = serialize_keyboard(getattr(message, "reply_markup", None))

    data: dict[str, Any] = {
        "id": _int_or_none(getattr(message, "id", None)),
        "chat_id": raw_chat_id,
        "chat_type": type(chat).__name__ if chat is not None else None,
        "sender_id": raw_sender_id,
        "sender_name": display_name(sender) if sender is not None else None,
        "sender": sender_data,
        "text": text if isinstance(text, str) else str(text),
        "date": iso(getattr(message, "date", None)),
        "edit_date": iso(getattr(message, "edit_date", None)),
        "is_outgoing": outgoing,
        "is_read": is_read,
        "is_pinned": bool(getattr(message, "pinned", False)),
        "is_silent": bool(getattr(message, "silent", False)),
        "is_post": bool(getattr(message, "post", False)),
        "is_from_scheduled": bool(getattr(message, "from_scheduled", False)),
        "is_scheduled": bool(getattr(message, "is_scheduled", False)),
        "post_author": _str_or_none(getattr(message, "post_author", None)),
        "via_bot_id": _int_or_none(getattr(message, "via_bot_id", None)),
        "views": _int_or_none(getattr(message, "views", None)),
        "forwards": _int_or_none(getattr(message, "forwards", None)),
        "replies_count": replies_count,
        "grouped_id": str(grouped_id) if grouped_id is not None else None,
        "reply_to_message_id": _int_or_none(reply_id),
        "reply_to_top_id": _int_or_none(reply_top_id),
        "quote_text": quote_text,
        "forward": forward_data,
        "media": media,
        "buttons": button_rows,
        "reactions": serialize_reactions(getattr(message, "reactions", None)),
    }
    if chat is not None:
        data["chat"] = serialize_chat(chat)
    return data


def serialize_dialog(dialog: Any) -> dict[str, Any]:
    """Serialize a Telethon Dialog."""

    entity = getattr(dialog, "entity", None)
    raw = getattr(dialog, "dialog", None)
    chat = serialize_chat(entity) if entity is not None else {}
    last_message = getattr(dialog, "message", None)
    last_data = serialize_message(last_message, entity) if last_message is not None else None

    def from_raw(name: str, default: Any = None) -> Any:
        value = getattr(dialog, name, None)
        if value is None and raw is not None:
            value = getattr(raw, name, default)
        return value if value is not None else default

    folder_id = from_raw("folder_id")
    archived = getattr(dialog, "archived", None)
    if archived is None:
        archived = folder_id == 1

    muted = False
    notify = getattr(raw, "notify_settings", None) if raw is not None else None
    mute_until = getattr(notify, "mute_until", None)
    if isinstance(mute_until, datetime):
        if mute_until.tzinfo is None:
            mute_until = mute_until.replace(tzinfo=timezone.utc)
        muted = mute_until > datetime.now(timezone.utc)

    top_message_id = from_raw("top_message")
    if top_message_id is None and last_message is not None:
        top_message_id = getattr(last_message, "id", None)
    last_date = getattr(dialog, "date", None)
    if not isinstance(last_date, datetime) and last_message is not None:
        last_date = getattr(last_message, "date", None)

    return {
        "id": chat.get("id"),
        "name": getattr(dialog, "name", None) or chat.get("name"),
        "title": getattr(dialog, "title", None) or chat.get("title"),
        "type": chat.get("type"),
        "username": chat.get("username"),
        "chat": chat,
        "unread_count": int(from_raw("unread_count", 0) or 0),
        "unread_mentions_count": int(from_raw("unread_mentions_count", 0) or 0),
        "unread_reactions_count": int(from_raw("unread_reactions_count", 0) or 0),
        "pinned": bool(from_raw("pinned", False)),
        "archived": bool(archived),
        "muted": muted,
        "folder_id": _int_or_none(folder_id),
        "top_message_id": _int_or_none(top_message_id),
        "last_message_date": iso(last_date),
        "last_message": last_data,
    }


def serialize_sticker_set(sticker_set: Any) -> dict[str, Any]:
    return {
        "id": str(getattr(sticker_set, "id")) if getattr(sticker_set, "id", None) is not None else None,
        "access_hash": str(getattr(sticker_set, "access_hash"))
        if getattr(sticker_set, "access_hash", None) is not None
        else None,
        "title": _str_or_none(getattr(sticker_set, "title", None)),
        "short_name": _str_or_none(getattr(sticker_set, "short_name", None)),
        "count": _int_or_none(getattr(sticker_set, "count", None)),
        "official": bool(getattr(sticker_set, "official", False)),
        "masks": bool(getattr(sticker_set, "masks", False)),
        "emojis": bool(getattr(sticker_set, "emojis", False)),
        "archived": bool(getattr(sticker_set, "archived", False)),
        "installed_date": iso(getattr(sticker_set, "installed_date", None)),
    }


def serialize_member(user: Any) -> dict[str, Any]:
    data = serialize_user(user)
    participant = getattr(user, "participant", None)
    role = "member"
    if participant is not None:
        pname = type(participant).__name__
        if "Creator" in pname:
            role = "creator"
        elif "Admin" in pname:
            role = "admin"
        elif "Banned" in pname:
            role = "banned"
        elif "Left" in pname:
            role = "left"
    data["role"] = role
    data["rank"] = _str_or_none(getattr(participant, "rank", None))
    data["admin_rights"] = serialize_admin_rights(getattr(participant, "admin_rights", None))
    data["participant_type"] = type(participant).__name__ if participant is not None else None
    return data
