"""Group voice chat and live-location helpers."""

from __future__ import annotations

import secrets
from typing import Any

from telethon import functions, types

from ..errors import ValidationError
from ..serializers import iso, peer_id, serialize_chat, serialize_message, serialize_user
from .base import BaseService
from .common import (
    parse_schedule,
    require_channel,
    resolve_entity,
    resolve_input_peer,
    serialize_raw_send,
    validate_limit,
    validate_message_ids,
)
from .rate_limit import wait_for_send_slot


def _call_input(full_chat: Any) -> Any | None:
    call = getattr(full_chat, "call", None)
    if call is None:
        return None
    if isinstance(call, types.InputGroupCall):
        return call
    call_id = getattr(call, "id", None)
    access_hash = getattr(call, "access_hash", None)
    if isinstance(call_id, int) and isinstance(access_hash, int):
        return types.InputGroupCall(id=call_id, access_hash=access_hash)
    return None


def _serialize_call(call: Any) -> dict[str, Any] | None:
    if call is None:
        return None
    return {
        "id": getattr(call, "id", None),
        "access_hash": str(getattr(call, "access_hash"))
        if getattr(call, "access_hash", None) is not None
        else None,
        "participants_count": getattr(call, "participants_count", None),
        "title": getattr(call, "title", None),
        "join_muted": getattr(call, "join_muted", None),
        "can_start_video": getattr(call, "can_start_video", None),
        "record_video_active": getattr(call, "record_video_active", None),
        "rtmp_stream": getattr(call, "rtmp_stream", None),
        "schedule_date": iso(getattr(call, "schedule_date", None)),
        "version": getattr(call, "version", None),
        "unmuted_video_limit": getattr(call, "unmuted_video_limit", None),
    }


class CallsService(BaseService):
    def __init__(self, manager: Any) -> None:
        super().__init__(manager)
        self._call_sources: dict[int, int] = {}

    async def _active_call(self, client: Any, chat: str) -> tuple[Any, Any | None, Any]:
        entity = await resolve_entity(client, chat)
        channel = require_channel(entity, chat)
        full = await client(functions.channels.GetFullChannelRequest(channel))
        full_chat = getattr(full, "full_chat", full)
        call_ref = _call_input(full_chat)
        return entity, full_chat, call_ref

    async def get_group_call_info(self, *, chat: str) -> dict[str, Any]:
        client = await self._client()
        entity, full_chat, call_ref = await self._active_call(client, chat)
        if call_ref is None:
            return {
                "chat": chat,
                "chat_id": getattr(entity, "id", None),
                "active": False,
                "call": None,
            }
        result = await client(
            functions.phone.GetGroupCallRequest(call=call_ref, limit=100)
        )
        call_info = getattr(result, "call", None)
        if call_info is None:
            call_info = getattr(result, "phone_call", None)
        if call_info is None:
            for update in getattr(result, "updates", None) or []:
                candidate = getattr(update, "call", None)
                if candidate is not None:
                    call_info = candidate
                    break
        if call_info is None:
            call_info = getattr(full_chat, "call", None)
        return {
            "chat": chat,
            "chat_id": getattr(entity, "id", None),
            "active": True,
            "call": _serialize_call(call_info),
            "call_id": getattr(call_ref, "id", None),
        }

    async def list_group_call_participants(
        self, *, chat: str, limit: int = 100, offset: str = ""
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        if offset is not None and not isinstance(offset, str):
            raise ValidationError("مقدار offset برای اعضای تماس باید رشته باشد.")
        client = await self._client()
        entity, _, call_ref = await self._active_call(client, chat)
        if call_ref is None:
            return {
                "chat": chat,
                "chat_id": getattr(entity, "id", None),
                "active": False,
                "participants": [],
                "count": 0,
                "has_more": False,
                "next_offset": None,
            }
        result = await client(
            functions.phone.GetGroupParticipantsRequest(
                call=call_ref, ids=[], sources=[], offset=offset or "", limit=limit
            )
        )
        raw = list(getattr(result, "participants", None) or [])
        users_by_id: dict[int, Any] = {}
        for user in getattr(result, "users", None) or []:
            raw_id = getattr(user, "id", None)
            if isinstance(raw_id, int):
                users_by_id[raw_id] = user
            marked = peer_id(user)
            if marked is not None:
                users_by_id[marked] = user
        chats_by_id: dict[int, Any] = {}
        for item in getattr(result, "chats", None) or []:
            raw_id = getattr(item, "id", None)
            if isinstance(raw_id, int):
                chats_by_id[raw_id] = item
            marked = peer_id(item)
            if marked is not None:
                chats_by_id[marked] = item
        entries: list[dict[str, Any]] = []
        for participant in raw:
            target = getattr(participant, "peer", None)
            key = peer_id(target)
            entry: dict[str, Any] = {
                "peer_id": key,
                "source": getattr(participant, "source", None),
                "date": iso(getattr(participant, "date", None)),
                "muted": getattr(participant, "muted", None),
                "left": getattr(participant, "left", None),
                "is_self": bool(getattr(participant, "is_self", False)),
                "video_joined": getattr(participant, "video_joined", None),
                "can_self_unmute": getattr(participant, "can_self_unmute", None),
                "raised_hand": getattr(participant, "raised_hand", None),
            }
            raw_target_id = None
            if target is not None:
                raw_target_id = getattr(target, "user_id", None) or getattr(target, "channel_id", None)
            user = users_by_id.get(key) or (
                users_by_id.get(raw_target_id) if raw_target_id is not None else None
            )
            chat_entity = chats_by_id.get(key) or (
                chats_by_id.get(raw_target_id) if raw_target_id is not None else None
            )
            if user is not None:
                entry["user"] = serialize_user(user)
            elif chat_entity is not None:
                entry["chat"] = serialize_chat(chat_entity)
            entries.append(entry)
        next_offset = getattr(result, "next_offset", None)
        if not isinstance(next_offset, str) or not next_offset:
            next_offset = None
        total = getattr(result, "count", None)
        has_more = bool(next_offset) or len(entries) >= limit
        return {
            "chat": chat,
            "chat_id": getattr(entity, "id", None),
            "active": True,
            "call_id": getattr(call_ref, "id", None),
            "participants": entries,
            "count": len(entries),
            "total": total if isinstance(total, int) else None,
            "has_more": has_more,
            "next_offset": next_offset,
        }

    async def join_group_call(self, *, chat: str, muted: bool = True) -> dict[str, Any]:
        client = await self._client()
        entity, _, call_ref = await self._active_call(client, chat)
        if call_ref is None:
            raise ValidationError("تماس صوتی فعالی برای این گروه یا کانال پیدا نشد.")
        join_as = await resolve_input_peer(client, "me")
        result = await client(
            functions.phone.JoinGroupCallRequest(
                call=call_ref,
                join_as=join_as,
                params=types.DataJSON(data="{}"),
                muted=bool(muted) or None,
            )
        )
        source: int | None = None
        for update in getattr(result, "updates", None) or []:
            for participant in getattr(update, "participants", None) or []:
                if getattr(participant, "is_self", False):
                    candidate = getattr(participant, "source", None)
                    if isinstance(candidate, int):
                        source = candidate
                        break
            if source is not None:
                break
        call_id = getattr(call_ref, "id", None)
        if source is None:
            source = self._call_sources.get(call_id, 0) if isinstance(call_id, int) else 0
        if isinstance(call_id, int):
            self._call_sources[call_id] = source
        return {
            "chat": chat,
            "chat_id": getattr(entity, "id", None),
            "joined": True,
            "call_id": call_id,
            "source": source,
            "muted": bool(muted),
            "note": "این ابزار عضویت API را انجام می‌دهد؛ پخش یا شنیدن صدای واقعی به کلاینت WebRTC نیاز دارد.",
        }

    async def leave_group_call(
        self, *, chat: str, source: int | None = None
    ) -> dict[str, Any]:
        if source is not None and (
            isinstance(source, bool) or not isinstance(source, int) or source < 0
        ):
            raise ValidationError("شماره منبع (source) باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        entity, _, call_ref = await self._active_call(client, chat)
        if call_ref is None:
            raise ValidationError("تماس صوتی فعالی برای این گروه یا کانال پیدا نشد.")
        call_id = getattr(call_ref, "id", None)
        resolved_source = source
        if resolved_source is None and isinstance(call_id, int):
            resolved_source = self._call_sources.get(call_id)
        if resolved_source is None:
            try:
                participants = await client(
                    functions.phone.GetGroupParticipantsRequest(
                        call=call_ref, ids=[], sources=[], offset="", limit=100
                    )
                )
                for participant in getattr(participants, "participants", None) or []:
                    if getattr(participant, "is_self", False):
                        candidate = getattr(participant, "source", None)
                        if isinstance(candidate, int):
                            resolved_source = candidate
                            break
            except Exception:
                resolved_source = None
        if resolved_source is None:
            resolved_source = 0
        await client(
            functions.phone.LeaveGroupCallRequest(
                call=call_ref, source=int(resolved_source)
            )
        )
        if isinstance(call_id, int):
            self._call_sources.pop(call_id, None)
        return {
            "chat": chat,
            "chat_id": getattr(entity, "id", None),
            "left": True,
            "call_id": call_id,
            "source": int(resolved_source),
        }

    async def send_live_location(
        self,
        *,
        chat: str,
        latitude: float,
        longitude: float,
        period: int = 900,
        heading: int | None = None,
        proximity_alert_radius: int | None = None,
        reply_to: int | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        for name, value, low, high in (
            ("latitude", latitude, -90, 90),
            ("longitude", longitude, -180, 180),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= float(value) <= high:
                raise ValidationError(f"مقدار {name} باید عددی بین {low} تا {high} باشد.")
        if isinstance(period, bool) or not isinstance(period, int) or not 60 <= period <= 86400:
            raise ValidationError("مدت لوکیشن زنده (period) باید بین 60 تا 86400 ثانیه باشد.")
        if heading is not None:
            if isinstance(heading, bool) or not isinstance(heading, int) or not 0 <= heading <= 359:
                raise ValidationError("زاویه جهت (heading) باید بین 0 تا 359 باشد.")
        if proximity_alert_radius is not None:
            if (
                isinstance(proximity_alert_radius, bool)
                or not isinstance(proximity_alert_radius, int)
                or proximity_alert_radius < 0
            ):
                raise ValidationError("شعاع هشدار نزدیکی (proximity_alert_radius) باید عدد صحیح نامنفی باشد.")
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        client = await self._client()
        entity = await resolve_entity(client, chat)
        peer = await resolve_input_peer(client, chat)
        media = types.InputMediaGeoLive(
            geo_point=types.InputGeoPoint(lat=float(latitude), long=float(longitude)),
            period=period,
            heading=heading,
            proximity_notification_radius=proximity_alert_radius,
        )
        request = functions.messages.SendMediaRequest(
            peer=peer,
            media=media,
            message="",
            silent=bool(silent) or None,
            reply_to=types.InputReplyToMessage(reply_to_msg_id=reply_to)
            if reply_to is not None
            else None,
            random_id=secrets.randbits(63),
        )
        await wait_for_send_slot(self._manager)
        result = await client(request)
        message = await serialize_raw_send(client, result, entity, chat_ref=chat)
        return {
            "chat": chat,
            "live": True,
            "latitude": float(latitude),
            "longitude": float(longitude),
            "period": period,
            "heading": heading,
            "proximity_alert_radius": proximity_alert_radius,
            "message": message,
        }

    async def stop_live_location(self, *, chat: str, message_id: int) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.EditMessageRequest(
                peer=peer,
                id=message_id,
                media=types.InputMediaGeoLive(
                    geo_point=types.InputGeoPointEmpty(), stopped=True
                ),
            )
        )
        serialized = None
        if hasattr(result, "id") and hasattr(result, "peer_id"):
            serialized = serialize_message(result)
        return {
            "chat": chat,
            "message_id": message_id,
            "stopped": True,
            "message": serialized,
            "result_type": type(result).__name__ if result is not None else None,
        }
