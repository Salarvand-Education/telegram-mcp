"""Chat administration: notifications, admin log, invites, joins, bans, photo."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from telethon import functions, types

from ..errors import MediaError, ValidationError
from ..serializers import iso, peer_id, serialize_chat, serialize_peer, serialize_user
from .base import BaseService
from .cache import get_cache
from .common import (
    input_user,
    parse_iso_datetime,
    require_channel,
    resolve_entity,
    resolve_input_peer,
    validate_limit,
)

ADMIN_LOG_EVENT_FIELDS = {
    "join",
    "leave",
    "invite",
    "ban",
    "unban",
    "kick",
    "unkick",
    "promote",
    "demote",
    "info",
    "settings",
    "pinned",
    "edit",
    "delete",
    "group_call",
    "invites",
    "send",
    "forums",
    "sub_extend",
}


def _offset(value: int, *, name: str = "offset") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError(f"مقدار {name} باید عدد صحیح نامنفی باشد.")
    return value


def _plain(value: Any, *, depth: int = 0) -> Any:
    if depth > 4:
        return type(value).__name__
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return iso(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"bytes": len(bytes(value))}
    if isinstance(value, (list, tuple)):
        return [_plain(item, depth=depth + 1) for item in value]
    data: dict[str, Any] = {}
    for key, item in vars(value).items():
        if key.startswith("_") or key in {"flags"}:
            continue
        converted = _plain(item, depth=depth + 1)
        if converted is not None:
            data[key] = converted
    return data or type(value).__name__


def serialize_invite(invite: Any) -> dict[str, Any]:
    return {
        "link": getattr(invite, "link", None),
        "title": getattr(invite, "title", None),
        "admin_id": getattr(invite, "admin_id", None),
        "date": iso(getattr(invite, "date", None)),
        "start_date": iso(getattr(invite, "start_date", None)),
        "expire_date": iso(getattr(invite, "expire_date", None)),
        "revoked": bool(getattr(invite, "revoked", False)),
        "permanent": bool(getattr(invite, "permanent", False)),
        "request_needed": bool(getattr(invite, "request_needed", False)),
        "usage_limit": getattr(invite, "usage_limit", None),
        "usage": getattr(invite, "usage", None),
        "requested": getattr(invite, "requested", None),
    }


class ChatAdminService(BaseService):
    async def get_chat_notifications(self, *, chat: str) -> dict[str, Any]:
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.account.GetNotifySettingsRequest(peer=types.InputNotifyPeer(peer=peer))
        )
        settings = getattr(result, "settings", result)
        mute_until = getattr(settings, "mute_until", None)
        muted = False
        if isinstance(mute_until, datetime):
            current = mute_until
            if current.tzinfo is None:
                current = current.replace(tzinfo=timezone.utc)
            muted = current > datetime.now(timezone.utc)
        mutes = getattr(settings, "mute_until", None)
        if isinstance(mutes, int):
            muted = mutes > 0
        return {
            "chat": chat,
            "muted": muted,
            "mute_until": iso(mute_until) if isinstance(mute_until, datetime) else None,
            "silent": getattr(settings, "silent", None),
            "show_previews": getattr(settings, "show_previews", None),
        }

    async def set_chat_mute(
        self,
        *,
        chat: str,
        muted: bool = True,
        until: str | None = None,
        silent: bool | None = None,
        show_previews: bool | None = None,
    ) -> dict[str, Any]:
        mute_until: datetime
        if muted:
            if until:
                mute_until = parse_iso_datetime(until, field_name="until")
                if mute_until <= datetime.now(timezone.utc):
                    raise ValidationError("زمان پایان میوت (until) باید در آینده باشد.")
            else:
                mute_until = datetime.now(timezone.utc) + timedelta(days=3650)
        else:
            mute_until = datetime(1970, 1, 1, tzinfo=timezone.utc)
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        await client(
            functions.account.UpdateNotifySettingsRequest(
                peer=types.InputNotifyPeer(peer=peer),
                settings=types.InputPeerNotifySettings(
                    mute_until=mute_until,
                    silent=silent,
                    show_previews=show_previews,
                ),
            )
        )
        get_cache(self._manager).invalidate("chats:")
        return {
            "chat": chat,
            "muted": bool(muted),
            "mute_until": iso(mute_until) if muted and until else ("forever" if muted else None),
            "silent": silent,
            "show_previews": show_previews,
        }

    async def get_admin_log(
        self,
        *,
        chat: str,
        query: str | None = None,
        limit: int = 50,
        max_id: int = 0,
        min_id: int = 0,
        admins: list[str] | None = None,
        events: list[str] | None = None,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        _offset(max_id, name="max_id")
        _offset(min_id, name="min_id")
        client = await self._client()
        entity = await resolve_entity(client, chat)
        channel = require_channel(entity, chat)
        admin_inputs = []
        if admins:
            if not isinstance(admins, list):
                raise ValidationError("لیست ادمین‌ها (admins) باید لیست شناسه کاربر باشد.")
            for item in admins:
                admin_entity = await resolve_entity(client, item)
                admin_inputs.append(input_user(admin_entity))
        events_filter = None
        if events:
            if not isinstance(events, list):
                raise ValidationError("لیست رویدادها (events) باید لیست رشته باشد.")
            selected = []
            for name in events:
                key = str(name).strip().lower()
                if key not in ADMIN_LOG_EVENT_FIELDS:
                    raise ValidationError(
                        f"نوع رویداد «{name}» نامعتبر است.",
                        hint="مقادیر مجاز: " + "، ".join(sorted(ADMIN_LOG_EVENT_FIELDS)),
                    )
                selected.append(key)
            events_filter = types.ChannelAdminLogEventsFilter(
                **{key: True for key in selected}
            )
        fetch_limit = min(limit + 1, 100)
        result = await client(
            functions.channels.GetAdminLogRequest(
                channel=channel,
                q=(query or "").strip(),
                max_id=max_id,
                min_id=min_id,
                limit=fetch_limit,
                events_filter=events_filter,
                admins=admin_inputs or None,
            )
        )
        raw_events = list(getattr(result, "events", None) or [])
        has_more = len(raw_events) > limit or (limit == 100 and len(raw_events) == 100)
        page = raw_events[:limit]
        users_by_id: dict[int, Any] = {}
        for user in getattr(result, "users", None) or []:
            raw_id = getattr(user, "id", None)
            if isinstance(raw_id, int):
                users_by_id[raw_id] = user
            marked = peer_id(user)
            if marked is not None:
                users_by_id[marked] = user
        entries: list[dict[str, Any]] = []
        for event in page:
            action = getattr(event, "action", None)
            actor_id = getattr(event, "user_id", None)
            actor = users_by_id.get(actor_id) if isinstance(actor_id, int) else None
            entry: dict[str, Any] = {
                "id": getattr(event, "id", None),
                "date": iso(getattr(event, "date", None)),
                "user_id": actor_id,
                "action_type": type(action).__name__ if action is not None else None,
                "action": _plain(action) if action is not None else None,
            }
            if actor is not None:
                entry["user"] = serialize_user(actor)
            entries.append(entry)
        return {
            "chat": chat,
            "query": (query or "").strip() or None,
            "events": entries,
            "count": len(entries),
            "has_more": has_more,
            "next_max_id": entries[-1]["id"] if has_more and entries else None,
        }

    async def create_invite_link(
        self,
        *,
        chat: str,
        title: str | None = None,
        expire_date: str | None = None,
        usage_limit: int | None = None,
        request_needed: bool = False,
    ) -> dict[str, Any]:
        clean_title = None
        if title is not None:
            clean_title = title.strip() if isinstance(title, str) else ""
            if not clean_title:
                raise ValidationError("عنوان لینک دعوت نمی‌تواند خالی باشد.")
            if len(clean_title) > 32:
                raise ValidationError("عنوان لینک دعوت بیشتر از 32 کاراکتر است.")
        expire_dt = None
        if expire_date:
            expire_dt = parse_iso_datetime(expire_date, field_name="expire_date")
            if expire_dt <= datetime.now(timezone.utc):
                raise ValidationError("تاریخ انقضای لینک باید در آینده باشد.")
        if usage_limit is not None:
            if isinstance(usage_limit, bool) or not isinstance(usage_limit, int) or usage_limit < 1:
                raise ValidationError("محدودیت استفاده (usage_limit) باید عدد صحیح مثبت باشد.")
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.ExportChatInviteRequest(
                peer=peer,
                title=clean_title,
                expire_date=expire_dt,
                usage_limit=usage_limit,
                request_needed=True if request_needed else None,
            )
        )
        get_cache(self._manager).invalidate("chats:")
        return {
            "chat": chat,
            "created": True,
            "invite": serialize_invite(result),
        }

    async def list_invite_links(
        self,
        *,
        chat: str,
        limit: int = 50,
        offset_date: str | None = None,
        offset_link: str | None = None,
        revoked: bool | None = None,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        me = await client.get_me()
        if me is None:
            raise ValidationError("اطلاعات حساب فعلی دریافت نشد.")
        offset_dt = (
            parse_iso_datetime(offset_date, field_name="offset_date") if offset_date else None
        )
        result = await client(
            functions.messages.GetExportedChatInvitesRequest(
                peer=peer,
                admin_id=input_user(me),
                limit=limit + 1,
                revoked=revoked,
                offset_date=offset_dt,
                offset_link=(offset_link or None),
            )
        )
        invites = list(getattr(result, "invites", None) or [])
        has_more = len(invites) > limit
        page = invites[:limit]
        items = [serialize_invite(invite) for invite in page]
        last = page[-1] if has_more and page else None
        return {
            "chat": chat,
            "invites": items,
            "count": len(items),
            "has_more": has_more,
            "next_offset_link": getattr(last, "link", None) if last is not None else None,
            "next_offset_date": iso(getattr(last, "date", None)) if last is not None else None,
        }

    async def revoke_invite_link(self, *, chat: str, link: str) -> dict[str, Any]:
        if not isinstance(link, str) or not link.strip():
            raise ValidationError("لینک دعوت خالی است.")
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.EditExportedChatInviteRequest(
                peer=peer, link=link.strip(), revoked=True
            )
        )
        get_cache(self._manager).invalidate("chats:")
        invite = getattr(result, "invite", None)
        return {
            "chat": chat,
            "revoked": True,
            "link": link.strip(),
            "invite": serialize_invite(invite) if invite is not None else None,
        }

    async def delete_invite_link(self, *, chat: str, link: str) -> dict[str, Any]:
        if not isinstance(link, str) or not link.strip():
            raise ValidationError("لینک دعوت خالی است.")
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        await client(
            functions.messages.DeleteExportedChatInviteRequest(
                peer=peer, link=link.strip()
            )
        )
        return {"chat": chat, "deleted": True, "link": link.strip()}

    async def approve_join_request(self, *, chat: str, user: str) -> dict[str, Any]:
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        user_entity = await resolve_entity(client, user)
        target = input_user(user_entity)
        await client(
            functions.messages.HideChatJoinRequestRequest(
                peer=peer, user_id=target, approved=True
            )
        )
        get_cache(self._manager).invalidate("chats:")
        return {"chat": chat, "user_id": getattr(user_entity, "id", None), "approved": True}

    async def reject_join_request(self, *, chat: str, user: str) -> dict[str, Any]:
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        user_entity = await resolve_entity(client, user)
        target = input_user(user_entity)
        await client(
            functions.messages.HideChatJoinRequestRequest(
                peer=peer, user_id=target, approved=False
            )
        )
        return {"chat": chat, "user_id": getattr(user_entity, "id", None), "approved": False}

    async def approve_all_join_requests(
        self, *, chat: str, link: str | None = None
    ) -> dict[str, Any]:
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        await client(
            functions.messages.HideAllChatJoinRequestsRequest(
                peer=peer,
                approved=True,
                link=(link.strip() if isinstance(link, str) and link.strip() else None),
            )
        )
        get_cache(self._manager).invalidate("chats:")
        return {
            "chat": chat,
            "approved_all": True,
            "link": link.strip() if isinstance(link, str) and link.strip() else None,
        }

    async def list_banned_members(
        self,
        *,
        chat: str,
        mode: str = "banned",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=200)
        offset = _offset(offset)
        mode_key = (mode or "").strip().lower()
        if mode_key not in {"banned", "kicked"}:
            raise ValidationError(
                "حالت (mode) نامعتبر است.", hint="مقادیر مجاز: banned، kicked"
            )
        client = await self._client()
        entity = await resolve_entity(client, chat)
        channel = require_channel(entity, chat)
        filter_obj = (
            types.ChannelParticipantsBanned(q="")
            if mode_key == "banned"
            else types.ChannelParticipantsKicked(q="")
        )
        result = await client(
            functions.channels.GetParticipantsRequest(
                channel=channel,
                filter=filter_obj,
                offset=offset,
                limit=limit,
                hash=0,
            )
        )
        participants = list(getattr(result, "participants", None) or [])
        users_by_id: dict[int, Any] = {}
        for user in getattr(result, "users", None) or []:
            raw_id = getattr(user, "id", None)
            if isinstance(raw_id, int):
                users_by_id[raw_id] = user
            marked = peer_id(user)
            if marked is not None:
                users_by_id[marked] = user
        entries: list[dict[str, Any]] = []
        for participant in participants:
            target = getattr(participant, "peer", None)
            key = peer_id(target)
            rights = getattr(participant, "banned_rights", None)
            entry: dict[str, Any] = {
                "peer_id": key,
                "peer": serialize_peer(target),
                "kicked_by": getattr(participant, "kicked_by", None),
                "date": iso(getattr(participant, "date", None)),
                "left": getattr(participant, "left", None),
                "role": (
                    "kicked"
                    if mode_key == "kicked"
                    or (rights is not None and bool(getattr(rights, "view_messages", False)))
                    else "restricted"
                ),
                "restrictions": _plain(rights) if rights is not None else None,
            }
            raw_target_id = None
            if target is not None:
                raw_target_id = getattr(target, "user_id", None) or getattr(target, "channel_id", None) or getattr(target, "chat_id", None)
            user = users_by_id.get(key) or (users_by_id.get(raw_target_id) if raw_target_id is not None else None)
            if user is not None:
                entry["user"] = serialize_user(user)
            entries.append(entry)
        total = getattr(result, "count", None)
        has_more = (
            offset + limit < int(total)
            if isinstance(total, int)
            else len(participants) >= limit
        )
        return {
            "chat": chat,
            "mode": mode_key,
            "members": entries,
            "count": len(entries),
            "total": total if isinstance(total, int) else None,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    @staticmethod
    def _ban_rights(until: datetime | None, *, banned: bool) -> Any:
        value = bool(banned)
        return types.ChatBannedRights(
            until_date=until,
            view_messages=value,
            send_messages=value,
            send_media=value,
            send_stickers=value,
            send_gifs=value,
            send_games=value,
            send_inline=value,
            embed_links=value,
            send_polls=value,
        )

    async def ban_member(
        self, *, chat: str, user: str, until_date: str | None = None
    ) -> dict[str, Any]:
        until = None
        if until_date:
            until = parse_iso_datetime(until_date, field_name="until_date")
            if until <= datetime.now(timezone.utc):
                raise ValidationError("زمان پایان بن (until_date) باید در آینده باشد.")
        client = await self._client()
        entity = await resolve_entity(client, chat)
        channel = require_channel(entity, chat)
        participant = await resolve_input_peer(client, user)
        await client(
            functions.channels.EditBannedRequest(
                channel=channel,
                participant=participant,
                banned_rights=self._ban_rights(until, banned=True),
            )
        )
        get_cache(self._manager).invalidate("chats:")
        return {
            "chat": chat,
            "user": user,
            "banned": True,
            "until_date": iso(until) if until is not None else None,
        }

    async def unban_member(self, *, chat: str, user: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, chat)
        channel = require_channel(entity, chat)
        participant = await resolve_input_peer(client, user)
        await client(
            functions.channels.EditBannedRequest(
                channel=channel,
                participant=participant,
                banned_rights=self._ban_rights(None, banned=False),
            )
        )
        get_cache(self._manager).invalidate("chats:")
        return {"chat": chat, "user": user, "unbanned": True}

    async def set_chat_photo(self, *, chat: str, file_path: str) -> dict[str, Any]:
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValidationError("مسیر فایل عکس خالی است.")
        path = Path(file_path).expanduser().resolve()
        if not path.exists() or not path.is_file():
            raise MediaError("فایل عکس پیدا نشد.", hint=f"مسیر بررسی‌شده: {path}")
        client = await self._client()
        entity = await resolve_entity(client, chat)
        uploaded = await client.upload_file(str(path))
        photo = types.InputChatUploadedPhoto(file=uploaded)
        kind = type(entity).__name__
        if isinstance(entity, types.Channel) or "Channel" in kind:
            await client(
                functions.channels.EditPhotoRequest(
                    channel=require_channel(entity, chat), photo=photo
                )
            )
        elif isinstance(entity, types.Chat) or kind == "Chat":
            await client(
                functions.messages.EditChatPhotoRequest(
                    chat_id=entity.id, photo=photo
                )
            )
        else:
            raise ValidationError("عکس گروه فقط برای گروه، سوپرگروه یا کانال قابل تنظیم است.")
        get_cache(self._manager).invalidate("chats:")
        return {
            "chat": chat,
            "updated": True,
            "file_name": path.name,
            "chat_type": serialize_chat(entity).get("type"),
        }

    async def get_supergroup_info(self, *, chat: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, chat)
        if not (isinstance(entity, types.Channel) or "Channel" in type(entity).__name__):
            raise ValidationError("این شناسه مربوط به سوپرگروه یا کانال نیست.")
        full = await client(
            functions.channels.GetFullChannelRequest(require_channel(entity, chat))
        )
        data = serialize_chat(entity, full)
        full_chat = getattr(full, "full_chat", None)
        return {
            "chat": data,
            "supergroup": {
                "id": data.get("id"),
                "title": data.get("title"),
                "username": data.get("username"),
                "about": data.get("about"),
                "participants_count": data.get("participants_count"),
                "is_forum": data.get("is_forum"),
                "is_megagroup": data.get("is_megagroup"),
                "is_broadcast": data.get("is_broadcast"),
                "slowmode_seconds": data.get("slowmode_seconds"),
                "linked_chat_id": data.get("linked_chat_id"),
                "join_request": data.get("join_request"),
                "join_to_send": data.get("join_to_send"),
                "can_view_participants": data.get("can_view_participants"),
                "pinned_msg_id": data.get("pinned_msg_id"),
                "has_scheduled": data.get("has_scheduled"),
                "call": _plain(getattr(full_chat, "call", None))
                if getattr(full_chat, "call", None) is not None
                else None,
            },
        }
