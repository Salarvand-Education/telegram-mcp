"""Creating and managing groups, supergroups and channels."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from telethon import functions, types

from ..errors import ValidationError
from ..serializers import display_name, serialize_chat, serialize_member
from .base import BaseService
from .common import (
    first_chat,
    input_user,
    normalize_ref,
    require_channel,
    resolve_entity,
    resolve_users,
    validate_limit,
)

_USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{4,31}$")
_INVITE_HASH_RE = re.compile(r"^[A-Za-z0-9_-]{5,}$")
_TELEGRAM_HOSTS = {"t.me", "www.t.me", "telegram.me", "www.telegram.me", "telegram.dog", "www.telegram.dog"}


def _validate_title(title: str) -> str:
    if not isinstance(title, str) or not title.strip():
        raise ValidationError("عنوان گروه یا کانال نمی‌تواند خالی باشد.")
    title = title.strip()
    if len(title) > 128:
        raise ValidationError("عنوان گروه یا کانال بیشتر از 128 کاراکتر است.")
    return title


def _validate_username(username: str | None) -> str | None:
    if username is None or not str(username).strip():
        return None
    value = str(username).strip().lstrip("@")
    if not _USERNAME_RE.match(value):
        raise ValidationError(
            "نام کاربری نامعتبر است.",
            hint="نام کاربری باید 5 تا 32 کاراکتر انگلیسی، عدد یا _ باشد و با حرف شروع شود.",
        )
    return value


class GroupsService(BaseService):
    async def create_group(self, *, title: str, user_ids: list[str | int]) -> dict[str, Any]:
        title = _validate_title(title)
        if not user_ids:
            raise ValidationError("برای ساخت گروه حداقل یک کاربر دیگر لازم است.")
        client = await self._client()
        users = await resolve_users(client, list(user_ids))
        request = functions.messages.CreateChatRequest(
            users=[input_user(user) for user in users], title=title
        )
        result = await client(request)
        chat = first_chat(result)
        if chat is None:
            return {
                "created": True,
                "title": title,
                "requested_members": len(users),
                "raw_result_type": type(result).__name__,
            }
        return {"chat": serialize_chat(chat), "requested_members": len(users)}

    async def create_channel(
        self,
        *,
        title: str,
        about: str = "",
        megagroup: bool = False,
        username: str | None = None,
    ) -> dict[str, Any]:
        title = _validate_title(title)
        about_text = (about or "").strip()
        if len(about_text) > 255:
            raise ValidationError("توضیحات کانال بیشتر از 255 کاراکتر است.")
        clean_username = _validate_username(username)
        client = await self._client()
        request = functions.channels.CreateChannelRequest(
            title=title,
            about=about_text,
            broadcast=not megagroup,
            megagroup=bool(megagroup),
        )
        result = await client(request)
        chat = first_chat(result)
        if chat is None:
            return {
                "created": True,
                "title": title,
                "about": about_text,
                "is_megagroup": bool(megagroup),
                "username": clean_username,
                "raw_result_type": type(result).__name__,
            }
        if clean_username is not None:
            await client(
                functions.channels.UpdateUsernameRequest(
                    channel=require_channel(chat, title), username=clean_username
                )
            )
            try:
                setattr(chat, "username", clean_username)
            except Exception:
                pass
        return {"chat": serialize_chat(chat)}

    async def add_members(self, *, chat: str, user_ids: list[str | int]) -> dict[str, Any]:
        if not user_ids:
            raise ValidationError("حداقل یک شناسه کاربر لازم است.")
        client = await self._client()
        entity = await resolve_entity(client, chat)
        users = await resolve_users(client, list(user_ids))
        inputs = [input_user(user) for user in users]

        if isinstance(entity, types.Channel) or "Channel" in type(entity).__name__:
            await client(
                functions.channels.InviteToChannelRequest(
                    channel=require_channel(entity, chat), users=inputs
                )
            )
        elif isinstance(entity, types.Chat) or type(entity).__name__ == "Chat":
            for target in inputs:
                await client(
                    functions.messages.AddChatUserRequest(
                        chat_id=entity.id, user_id=target, fwd_limit=100
                    )
                )
        else:
            raise ValidationError("نمی‌توان کاربر را به گفتگوی خصوصی اضافه کرد.")

        return {
            "chat": chat,
            "chat_id": getattr(entity, "id", None),
            "requested_user_ids": list(user_ids),
            "added_count": len(inputs),
        }

    async def remove_member(self, *, chat: str, user_id: str | int) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, chat)
        if "User" in type(entity).__name__:
            raise ValidationError("حذف عضو فقط در گروه و کانال ممکن است.")
        await client.kick_participant(entity, normalize_ref(user_id))
        return {"chat": chat, "user_id": user_id, "removed": True}

    async def promote_member(
        self,
        *,
        chat: str,
        user_id: str | int,
        rank: str | None = None,
        change_info: bool | None = True,
        post_messages: bool | None = None,
        edit_messages: bool | None = None,
        delete_messages: bool | None = True,
        ban_users: bool | None = True,
        invite_users: bool | None = True,
        pin_messages: bool | None = True,
        add_admins: bool | None = False,
        anonymous: bool | None = False,
        manage_call: bool | None = True,
        other: bool | None = None,
    ) -> dict[str, Any]:
        if rank is not None and len(rank) > 16:
            raise ValidationError("عنوان ادمین (rank) بیشتر از 16 کاراکتر است.")
        client = await self._client()
        entity = await resolve_entity(client, chat)
        user_entity = await resolve_entity(client, user_id)
        target = input_user(user_entity)

        if isinstance(entity, types.Chat) or type(entity).__name__ == "Chat":
            await client.edit_admin(entity, normalize_ref(user_id), is_admin=True, title=rank or "")
        elif isinstance(entity, types.Channel) or "Channel" in type(entity).__name__:
            is_broadcast = bool(getattr(entity, "broadcast", False))
            if is_broadcast:
                if post_messages is None:
                    post_messages = True
                if edit_messages is None:
                    edit_messages = True
            rights_values = {
                "change_info": change_info,
                "post_messages": post_messages,
                "edit_messages": edit_messages,
                "delete_messages": delete_messages,
                "ban_users": ban_users,
                "invite_users": invite_users,
                "pin_messages": pin_messages,
                "add_admins": add_admins,
                "anonymous": anonymous,
                "manage_call": manage_call,
                "other": other,
            }
            rights = types.ChatAdminRights(
                **{key: bool(value) for key, value in rights_values.items() if value is not None}
            )
            await client(
                functions.channels.EditAdminRequest(
                    channel=require_channel(entity, chat),
                    user_id=target,
                    admin_rights=rights,
                    rank=rank or "",
                )
            )
        else:
            raise ValidationError("این عملیات فقط در گروه و کانال ممکن است.")

        return {
            "chat": chat,
            "user_id": user_id,
            "promoted": True,
            "rank": rank,
            "chat_type": serialize_chat(entity).get("type"),
        }

    async def demote_member(self, *, chat: str, user_id: str | int) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, chat)
        user_entity = await resolve_entity(client, user_id)
        target = input_user(user_entity)

        if isinstance(entity, types.Chat) or type(entity).__name__ == "Chat":
            await client(
                functions.messages.EditChatAdminRequest(
                    chat_id=entity.id, user_id=target, is_admin=False
                )
            )
        elif isinstance(entity, types.Channel) or "Channel" in type(entity).__name__:
            await client(
                functions.channels.EditAdminRequest(
                    channel=require_channel(entity, chat),
                    user_id=target,
                    admin_rights=types.ChatAdminRights(),
                    rank="",
                )
            )
        else:
            raise ValidationError("این عملیات فقط در گروه و کانال ممکن است.")
        return {"chat": chat, "user_id": user_id, "demoted": True}

    async def leave_chat(self, *, chat: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, chat)
        if isinstance(entity, types.Channel) or "Channel" in type(entity).__name__:
            await client(functions.channels.LeaveChannelRequest(require_channel(entity, chat)))
        elif isinstance(entity, types.Chat) or type(entity).__name__ == "Chat":
            await client(
                functions.messages.DeleteChatUserRequest(
                    chat_id=entity.id, user_id=types.InputUserSelf(), revoke_history=False
                )
            )
        else:
            raise ValidationError(
                "ترک گفتگوی خصوصی معنی ندارد.",
                hint="برای پنهان کردن گفتگوی خصوصی از archive_chat یا حذف پیام‌ها استفاده کنید.",
            )
        return {"chat": chat, "left": True}

    async def join_chat(self, *, invite_link: str) -> dict[str, Any]:
        raw = (invite_link or "").strip()
        if not raw:
            raise ValidationError("لینک دعوت خالی است.")

        invite_hash: str | None = None
        username: str | None = None

        if raw.startswith("@"):
            username = raw[1:]
        elif "t.me/" in raw or "telegram.me/" in raw or "telegram.dog/" in raw:
            candidate = raw if "://" in raw else "https://" + raw.lstrip("/")
            parsed = urlparse(candidate)
            host = (parsed.hostname or "").lower()
            if host not in _TELEGRAM_HOSTS:
                raise ValidationError("دامنه لینک باید یکی از دامنه‌های تلگرام باشد.")
            path = parsed.path.strip("/")
            if path.startswith("+"):
                invite_hash = path[1:]
            elif path.lower().startswith("joinchat/"):
                invite_hash = path.split("/", 1)[1]
            else:
                username = path.split("/", 1)[0] if path else None
        elif raw.startswith("+") or raw.startswith("joinchat/"):
            invite_hash = raw.removeprefix("+").removeprefix("joinchat/")
        elif "/" not in raw and _INVITE_HASH_RE.match(raw) and not raw.startswith("@"):
            invite_hash = raw
        else:
            raise ValidationError(
                "لینک دعوت نامعتبر است.",
                hint="نمونه‌های مجاز: https://t.me/+AbCdEfGh، https://t.me/username، @username",
            )

        client = await self._client()
        if invite_hash:
            invite_hash = invite_hash.strip("/")
            if not _INVITE_HASH_RE.match(invite_hash):
                raise ValidationError("هش لینک دعوت نامعتبر است.")
            try:
                result = await client(functions.messages.ImportChatInviteRequest(invite_hash))
            except Exception as exc:
                if type(exc).__name__ == "UserAlreadyParticipantError":
                    chat = None
                    try:
                        check = await client(functions.messages.CheckChatInviteRequest(invite_hash))
                        chat = getattr(check, "chat", None)
                    except Exception:
                        chat = None
                    return {
                        "joined": True,
                        "already_member": True,
                        "chat": serialize_chat(chat) if chat is not None else None,
                    }
                raise
            chat = first_chat(result)
            return {
                "joined": True,
                "already_member": False,
                "chat": serialize_chat(chat) if chat is not None else None,
            }

        clean_username = (username or "").lstrip("@").strip()
        if not _USERNAME_RE.match(clean_username):
            raise ValidationError("نام کاربری موجود در لینک نامعتبر است.")
        entity = await resolve_entity(client, clean_username)
        if not ("Channel" in type(entity).__name__):
            raise ValidationError("این نام کاربری مربوط به کانال یا گروه نیست.")
        try:
            result = await client(
                functions.channels.JoinChannelRequest(channel=require_channel(entity, clean_username))
            )
        except Exception as exc:
            if type(exc).__name__ == "UserAlreadyParticipantError":
                return {
                    "joined": True,
                    "already_member": True,
                    "chat": serialize_chat(entity),
                }
            raise
        chat = first_chat(result) or entity
        return {
            "joined": True,
            "already_member": False,
            "chat": serialize_chat(chat) if chat is not None else None,
        }

    async def list_members(
        self,
        *,
        chat: str,
        limit: int = 50,
        search: str | None = None,
        only_admins: bool = False,
        offset: int = 0,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=200)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        search_text = (search or "").strip()
        needle = search_text.casefold()
        target = offset + limit + 1
        client = await self._client()
        entity = await resolve_entity(client, chat)
        if "User" in type(entity).__name__:
            raise ValidationError("گفتگوی خصوصی عضو ندارد.")

        is_channel = isinstance(entity, types.Channel) or "Channel" in type(entity).__name__
        fetch_limit = min(target * 3, 1000) if (only_admins or not is_channel) else target
        kwargs: dict[str, Any] = {}
        if search_text:
            kwargs["search"] = search_text
        if is_channel and only_admins:
            kwargs["filter"] = types.ChannelParticipantsAdmins()

        matched: list[dict[str, Any]] = []
        iterator = await client.get_participants(entity, limit=fetch_limit, **kwargs)
        for user in iterator:
            data = serialize_member(user)
            if only_admins and data["role"] not in {"admin", "creator"}:
                continue
            if needle:
                haystack = " ".join(
                    str(value or "")
                    for value in (data.get("name"), data.get("username"), data.get("first_name"), data.get("last_name"))
                ).casefold()
                if needle not in haystack:
                    continue
            matched.append(data)
            if len(matched) >= target:
                break

        has_more = len(matched) > offset + limit
        members = matched[offset : offset + limit]
        return {
            "chat": chat,
            "members": members,
            "count": len(members),
            "only_admins": bool(only_admins),
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def search_members(
        self, *, chat: str, query: str, limit: int = 20, offset: int = 0
    ) -> dict[str, Any]:
        if not isinstance(query, str) or not query.strip():
            raise ValidationError("عبارت جستجوی عضو خالی است.")
        result = await self.list_members(
            chat=chat, limit=limit, search=query, only_admins=False, offset=offset
        )
        result["query"] = query.strip()
        return result

    @staticmethod
    def _member_label(user: Any) -> str:
        return display_name(user) or str(getattr(user, "id", ""))
