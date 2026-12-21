"""Message reading, sending, editing and read-state operations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from telethon import functions, types
from telethon.tl.custom import Button

from ..errors import MessageNotFoundError, ValidationError
from ..serializers import iso, serialize_keyboard, serialize_message
from .base import BaseService
from .rate_limit import wait_for_send_slot
from .common import (
    normalize_ref,
    parse_iso_datetime,
    parse_schedule,
    resolve_input_peer,
    validate_limit,
    validate_message_ids,
)

PARSE_MODES = {None, "", "html", "md", "markdown"}


def _parse_mode(value: str | None) -> Any:
    if value is None or value == "":
        return ()
    mode = value.lower()
    if mode not in PARSE_MODES:
        raise ValidationError("مقدار parse_mode نامعتبر است.", hint="مقادیر مجاز: html، md، markdown")
    return mode


def build_inline_buttons(buttons: list[list[dict[str, Any]]]) -> list[list[Button]]:
    """Validate JSON button rows and convert them to Telethon Button objects."""

    if not isinstance(buttons, list) or not buttons:
        raise ValidationError("حداقل یک ردیف دکمه لازم است.")
    if len(buttons) > 100:
        raise ValidationError("تعداد ردیف‌های دکمه بیش از حد مجاز است.")
    result: list[list[Button]] = []
    for row_index, row in enumerate(buttons, start=1):
        if not isinstance(row, list) or not row:
            raise ValidationError(f"ردیف {row_index} دکمه باید لیست غیرخالی باشد.")
        if len(row) > 8:
            raise ValidationError(f"ردیف {row_index} بیش از 8 دکمه دارد.")
        converted_row: list[Button] = []
        for col_index, item in enumerate(row, start=1):
            if not isinstance(item, dict):
                raise ValidationError(f"دکمه ({row_index},{col_index}) باید شیء JSON باشد.")
            text = item.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ValidationError(f"متن دکمه ({row_index},{col_index}) خالی است.")
            text = text.strip()
            if len(text) > 142:
                raise ValidationError(f"متن دکمه ({row_index},{col_index}) بیش از 142 کاراکتر است.")
            url = item.get("url")
            data = item.get("data")
            has_url = isinstance(url, str) and url.strip() != ""
            has_data = data is not None and str(data) != ""
            if has_url == has_data:
                raise ValidationError(
                    f"دکمه ({row_index},{col_index}) باید دقیقاً یکی از فیلدهای url یا data را داشته باشد."
                )
            if has_url:
                url = url.strip()
                if not url.lower().startswith(("http://", "https://", "tg://")):
                    raise ValidationError(
                        f"آدرس دکمه ({row_index},{col_index}) باید با http://، https:// یا tg:// شروع شود."
                    )
                converted_row.append(Button.url(text, url))
            else:
                try:
                    converted_row.append(Button.inline(text, str(data)))
                except ValueError as exc:
                    raise ValidationError(
                        f"داده دکمه ({row_index},{col_index}) بیش از 64 بایت است."
                    ) from exc
        result.append(converted_row)
    return result


class MessagesService(BaseService):
    async def list_messages(
        self,
        *,
        chat: str,
        limit: int = 20,
        offset_id: int = 0,
        min_date: str | None = None,
        max_date: str | None = None,
        search: str | None = None,
        from_user: str | None = None,
        reverse: bool = False,
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        if isinstance(offset_id, bool) or not isinstance(offset_id, int) or offset_id < 0:
            raise ValidationError("مقدار offset_id باید عدد صحیح نامنفی باشد.")
        min_dt = parse_iso_datetime(min_date, field_name="min_date") if min_date else None
        max_dt = parse_iso_datetime(max_date, field_name="max_date") if max_date else None
        if min_dt is not None and max_dt is not None and min_dt > max_dt:
            raise ValidationError("min_date نمی‌تواند بعد از max_date باشد.")

        search_text = (search or "").strip() or None
        from_ref = normalize_ref(from_user) if from_user and from_user.strip() else None
        has_date_filter = min_dt is not None or max_dt is not None
        need = limit + 1
        matched: list[Any] = []
        current_offset = offset_id
        client = await self._client()

        while len(matched) < need:
            batch_limit = min(100, need) if not has_date_filter else min(100, max(need - len(matched), 20))
            kwargs: dict[str, Any] = {
                "limit": batch_limit,
                "offset_id": current_offset,
                "reverse": reverse,
            }
            if search_text:
                kwargs["search"] = search_text
            if from_ref is not None:
                kwargs["from_user"] = from_ref

            batch = list(await client.get_messages(chat, **kwargs) or [])
            if not batch:
                break

            for message in batch:
                date = getattr(message, "date", None)
                if isinstance(date, datetime) and date.tzinfo is None:
                    date = date.replace(tzinfo=timezone.utc)
                if min_dt is not None and isinstance(date, datetime) and date < min_dt:
                    continue
                if max_dt is not None and isinstance(date, datetime) and date > max_dt:
                    continue
                matched.append(message)
                if len(matched) >= need:
                    break

            if not has_date_filter or len(batch) < batch_limit or len(matched) >= need:
                break

            # With no date filter there is only one batch; with a date filter
            # stop once the whole next batch must be outside the range.
            last_date = getattr(batch[-1], "date", None)
            if isinstance(last_date, datetime):
                if last_date.tzinfo is None:
                    last_date = last_date.replace(tzinfo=timezone.utc)
                if not reverse and min_dt is not None and last_date < min_dt:
                    break
                if reverse and max_dt is not None and last_date > max_dt:
                    break
            next_offset = getattr(batch[-1], "id", None)
            if not isinstance(next_offset, int) or next_offset == current_offset:
                break
            current_offset = next_offset

        has_more = len(matched) > limit
        page = matched[:limit]
        next_offset_id = getattr(page[-1], "id", None) if has_more and page else None
        return {
            "chat": chat,
            "messages": [serialize_message(message) for message in page],
            "count": len(page),
            "has_more": has_more,
            "next_offset_id": next_offset_id,
        }

    async def get_message(self, *, chat: str, message_id: int) -> dict[str, Any]:
        ids = validate_message_ids(message_id)
        client = await self._client()
        result = await client.get_messages(chat, ids=ids[0])
        if isinstance(result, (list, tuple)):
            message = result[0] if result else None
        else:
            message = result
        if message is None:
            raise MessageNotFoundError(ids[0])
        return {"message": serialize_message(message)}

    async def get_outbox_read_date(self, *, chat: str, message_id: int) -> dict[str, Any]:
        ids = validate_message_ids(message_id)
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.GetOutboxReadDateRequest(peer=peer, msg_id=ids[0])
        )
        return {
            "chat": chat,
            "message_id": ids[0],
            "read_date": iso(getattr(result, "date", None)),
            "is_read": getattr(result, "date", None) is not None,
        }

    async def send_message(
        self,
        *,
        chat: str,
        text: str,
        reply_to: int | None = None,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
        link_preview: bool = True,
        noforwards: bool = False,
        buttons: list[list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(text, str) or text == "":
            raise ValidationError("متن پیام نمی‌تواند خالی باشد.")
        if len(text) > 4096:
            raise ValidationError("متن پیام بیشتر از 4096 کاراکتر است.")
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        mode = _parse_mode(parse_mode)
        schedule = parse_schedule(schedule_date)
        keyboard = build_inline_buttons(buttons) if buttons is not None else None

        client = await self._client()
        kwargs: dict[str, Any] = {
            "parse_mode": mode,
            "link_preview": bool(link_preview),
            "silent": bool(silent),
        }
        if reply_to is not None:
            kwargs["reply_to"] = reply_to
        if schedule is not None:
            kwargs["schedule"] = schedule
        if keyboard is not None:
            kwargs["buttons"] = keyboard
        if noforwards:
            kwargs["noforwards"] = True
        await wait_for_send_slot(self._manager)
        message = await client.send_message(chat, text, **kwargs)
        return {"message": serialize_message(message), "scheduled": schedule is not None}

    async def reply_to_message(
        self,
        *,
        chat: str,
        message_id: int,
        text: str,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        ids = validate_message_ids(message_id)
        return await self.send_message(
            chat=chat,
            text=text,
            reply_to=ids[0],
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
        )

    async def send_buttons(
        self,
        *,
        chat: str,
        text: str,
        buttons: list[list[dict[str, Any]]],
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        return await self.send_message(
            chat=chat,
            text=text,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
            buttons=buttons,
        )

    async def edit_message(
        self,
        *,
        chat: str,
        message_id: int,
        text: str,
        parse_mode: str | None = None,
    ) -> dict[str, Any]:
        ids = validate_message_ids(message_id)
        if not isinstance(text, str) or text == "":
            raise ValidationError("متن جدید پیام نمی‌تواند خالی باشد.")
        if len(text) > 4096:
            raise ValidationError("متن پیام بیشتر از 4096 کاراکتر است.")
        client = await self._client()
        message = await client.edit_message(chat, ids[0], text, parse_mode=_parse_mode(parse_mode))
        return {"message": serialize_message(message), "edited": True}

    async def forward_messages(
        self,
        *,
        from_chat: str,
        message_ids: list[int] | int,
        to_chat: str,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        ids = validate_message_ids(message_ids)
        schedule = parse_schedule(schedule_date)
        client = await self._client()
        kwargs: dict[str, Any] = {"from_peer": from_chat, "silent": bool(silent)}
        if schedule is not None:
            kwargs["schedule"] = schedule
        result = await client.forward_messages(to_chat, ids, **kwargs)
        messages = list(result or [])
        return {
            "from_chat": from_chat,
            "to_chat": to_chat,
            "message_ids": ids,
            "messages": [serialize_message(message) for message in messages],
            "count": len(messages),
            "scheduled": schedule is not None,
        }

    async def delete_messages(
        self, *, chat: str, message_ids: list[int] | int, revoke: bool = True
    ) -> dict[str, Any]:
        ids = validate_message_ids(message_ids)
        client = await self._client()
        await client.delete_messages(chat, ids, revoke=bool(revoke))
        return {"chat": chat, "deleted_message_ids": ids, "revoked_for_everyone": bool(revoke)}

    async def pin_message(
        self, *, chat: str, message_id: int | None = None, notify: bool = False, unpin: bool = False
    ) -> dict[str, Any]:
        if message_id is not None:
            message_id = validate_message_ids(message_id)[0]
        client = await self._client()
        if unpin:
            await client.unpin_message(chat, message_id, notify=bool(notify))
        else:
            if message_id is None:
                raise ValidationError("برای پین کردن، شناسه پیام لازم است.")
            await client.pin_message(chat, message_id, notify=bool(notify))
        return {"chat": chat, "message_id": message_id, "pinned": not unpin, "notify": bool(notify)}

    async def mark_read(
        self,
        *,
        chat: str,
        message_id: int | None = None,
        clear_mentions: bool = False,
        clear_reactions: bool = False,
    ) -> dict[str, Any]:
        if message_id is not None:
            message_id = validate_message_ids(message_id)[0]
        client = await self._client()
        kwargs: dict[str, Any] = {
            "clear_mentions": bool(clear_mentions),
            "clear_reactions": bool(clear_reactions),
        }
        if message_id is not None:
            kwargs["message"] = message_id
        result = await client.send_read_acknowledge(chat, **kwargs)
        return {
            "chat": chat,
            "up_to_message_id": message_id,
            "marked_read": bool(result) if result is not None else True,
        }

    async def get_message_buttons(self, *, chat: str, message_id: int) -> dict[str, Any]:
        ids = validate_message_ids(message_id)
        client = await self._client()
        message = await client.get_messages(chat, ids=ids[0])
        if isinstance(message, (list, tuple)):
            message = message[0] if message else None
        if message is None:
            raise MessageNotFoundError(ids[0])
        markup = getattr(message, "reply_markup", None)
        buttons = serialize_keyboard(markup)
        return {
            "chat": chat,
            "message_id": ids[0],
            "has_buttons": bool(buttons),
            "buttons": buttons,
            "markup_type": type(markup).__name__ if markup is not None else None,
        }
