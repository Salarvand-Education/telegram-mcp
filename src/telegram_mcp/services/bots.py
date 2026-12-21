"""Bot helpers: command list, inline queries, buttons, dice and games."""

from __future__ import annotations

import secrets
from typing import Any

from telethon import functions, types

from ..errors import MessageNotFoundError, ValidationError
from ..serializers import serialize_message
from .base import BaseService
from .common import (
    input_user,
    resolve_entity,
    resolve_input_peer,
    serialize_raw_send,
    validate_message_ids,
)
from .rate_limit import wait_for_send_slot

DICE_EMOJIS = {"🎲", "🎯", "🏀", "⚽", "🎳", "🎰"}


def _serialize_inline_result(item: Any) -> dict[str, Any]:
    send_message = getattr(item, "send_message", None)
    send_kind = type(send_message).__name__ if send_message is not None else None
    text = getattr(send_message, "message", None)
    markup = getattr(send_message, "reply_markup", None)
    return {
        "id": getattr(item, "id", None),
        "type": getattr(item, "type", None),
        "title": getattr(item, "title", None),
        "description": getattr(item, "description", None),
        "url": getattr(item, "url", None),
        "send_message_type": send_kind,
        "send_message_text": text if isinstance(text, str) else None,
        "has_buttons": bool(getattr(markup, "rows", None)),
    }


def _serialize_inline_response(bot: Any, query: str, result: Any) -> dict[str, Any]:
    results = [
        _serialize_inline_result(item)
        for item in (getattr(result, "results", None) or [])
    ]
    switch_pm = getattr(result, "switch_pm", None)
    return {
        "bot": bot,
        "query": query,
        "results": results,
        "count": len(results),
        "next_offset": getattr(result, "next_offset", None),
        "query_id": str(getattr(result, "query_id"))
        if getattr(result, "query_id", None) is not None
        else None,
        "cache_time": getattr(result, "cache_time", None),
        "gallery": bool(getattr(result, "gallery", False)),
        "switch_pm": {
            "text": getattr(switch_pm, "text", None),
            "start_param": getattr(switch_pm, "start_param", None),
        }
        if switch_pm is not None
        else None,
    }


class BotsService(BaseService):
    async def get_bot_commands(self, *, bot: str) -> dict[str, Any]:
        client = await self._client()
        entity = await resolve_entity(client, bot)
        if not ("User" in type(entity).__name__):
            raise ValidationError("این شناسه مربوط به یک ربات یا کاربر نیست.")
        full = await client(
            functions.users.GetFullUserRequest(id=input_user(entity))
        )
        full_user = getattr(full, "full_user", full)
        bot_info = getattr(full_user, "bot_info", None)
        description = getattr(bot_info, "description", None) if bot_info is not None else None
        commands: list[dict[str, Any]] = []
        for item in getattr(bot_info, "commands", None) or []:
            commands.append(
                {
                    "command": getattr(item, "command", None),
                    "description": getattr(item, "description", None),
                    "ephemeral": bool(getattr(item, "ephemeral", False)),
                }
            )
        return {
            "bot": bot,
            "is_bot": bool(getattr(entity, "bot", False)) or bot_info is not None,
            "description": description,
            "commands": commands,
            "count": len(commands),
        }

    async def inline_query_bot(
        self,
        *,
        bot: str,
        query: str = "",
        chat: str | None = None,
        offset: str = "",
    ) -> dict[str, Any]:
        if not isinstance(query, str):
            raise ValidationError("عبارت جستجوی اینلاین باید متن باشد.")
        if len(query) > 256:
            raise ValidationError("عبارت جستجوی اینلاین بیشتر از 256 کاراکتر است.")
        if offset is not None and not isinstance(offset, str):
            raise ValidationError("مقدار offset باید رشته باشد.")
        client = await self._client()
        bot_entity = await resolve_entity(client, bot)
        if not ("User" in type(bot_entity).__name__):
            raise ValidationError("شناسه داده‌شده مربوط به ربات نیست.")
        peer = await resolve_input_peer(client, chat) if chat else await resolve_input_peer(client, "me")
        result = await client(
            functions.messages.GetInlineBotResultsRequest(
                bot=input_user(bot_entity),
                peer=peer,
                query=query,
                offset=offset or "",
            )
        )
        payload = _serialize_inline_response(bot, query, result)
        payload["chat"] = chat
        return payload

    async def click_message_button(
        self,
        *,
        chat: str,
        message_id: int,
        row: int = 0,
        column: int = 0,
    ) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        if isinstance(row, bool) or not isinstance(row, int) or row < 0:
            raise ValidationError("شماره ردیف دکمه باید عدد صحیح نامنفی باشد.")
        if isinstance(column, bool) or not isinstance(column, int) or column < 0:
            raise ValidationError("شماره ستون دکمه باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        message = await client.get_messages(chat, ids=message_id)
        if isinstance(message, (list, tuple)):
            message = message[0] if message else None
        if message is None:
            raise MessageNotFoundError(message_id)
        markup = getattr(message, "reply_markup", None)
        rows = list(getattr(markup, "rows", None) or [])
        if not rows:
            raise ValidationError("این پیام دکمه‌ای ندارد.")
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
        type_obj = getattr(button, "type", None)
        type_name = type(type_obj).__name__ if type_obj is not None else "Text"
        text = getattr(button, "text", None)
        peer = await resolve_input_peer(client, chat)
        base: dict[str, Any] = {
            "chat": chat,
            "message_id": message_id,
            "row": row,
            "column": column,
            "button_text": text,
            "button_type": type_name,
        }

        if "Callback" in type_name:
            raw_data = getattr(button, "data", None)
            if raw_data is None:
                raw_data = getattr(type_obj, "data", None)
            if isinstance(raw_data, str):
                raw_data = raw_data.encode("utf-8")
            if not isinstance(raw_data, (bytes, bytearray)) or not raw_data:
                raise ValidationError("دکمه انتخاب‌شده داده کالبک ندارد.")
            answer = await client(
                functions.messages.GetBotCallbackAnswerRequest(
                    peer=peer, msg_id=message_id, data=bytes(raw_data)
                )
            )
            base.update(
                {
                    "kind": "callback",
                    "callback_data": bytes(raw_data).decode("utf-8", errors="replace"),
                    "answer": getattr(answer, "message", None),
                    "url": getattr(answer, "url", None),
                    "alert": bool(getattr(answer, "alert", False)),
                }
            )
            return base

        if "WebView" in type_name:
            base.update(
                {
                    "kind": "webview",
                    "url": getattr(type_obj, "url", None) or getattr(button, "url", None),
                }
            )
            return base

        if "Url" in type_name:
            base.update(
                {
                    "kind": "url",
                    "url": getattr(type_obj, "url", None) or getattr(button, "url", None),
                }
            )
            return base

        if "SwitchInline" in type_name:
            query = getattr(type_obj, "query", None) or getattr(button, "query", None) or ""
            base.update(
                {
                    "kind": "switch_inline",
                    "query": query,
                    "same_peer": getattr(type_obj, "same_peer", None),
                    "inline_results": None,
                }
            )
            via_bot_id = getattr(message, "via_bot_id", None)
            if isinstance(via_bot_id, int):
                try:
                    bot_entity = await client.get_entity(via_bot_id)
                    result = await client(
                        functions.messages.GetInlineBotResultsRequest(
                            bot=input_user(bot_entity),
                            peer=peer,
                            query=query,
                            offset="",
                        )
                    )
                    base["inline_results"] = _serialize_inline_response(
                        str(via_bot_id), query, result
                    )
                except Exception:
                    base["inline_results"] = None
            else:
                base["hint"] = "شناسه ربات فرستنده دکمه در پیام نیست؛ از inline_query_bot با شناسه ربات استفاده کنید."
            return base

        if "Copy" in type_name:
            base.update(
                {
                    "kind": "copy",
                    "copy_text": getattr(type_obj, "copy_text", None)
                    or getattr(button, "copy_text", None),
                }
            )
            return base

        if "Game" in type_name:
            answer = await client(
                functions.messages.GetBotCallbackAnswerRequest(
                    peer=peer, msg_id=message_id, game=True
                )
            )
            base.update(
                {
                    "kind": "game",
                    "url": getattr(answer, "url", None),
                    "answer": getattr(answer, "message", None),
                    "alert": bool(getattr(answer, "alert", False)),
                }
            )
            return base

        if "Buy" in type_name:
            base["kind"] = "buy"
            base["hint"] = "دکمه خرید به پرداخت درون‌برنامه‌ای نیاز دارد."
            return base

        base["kind"] = "unknown"
        base["raw"] = {
            key: value
            for key, value in vars(type_obj).items()
            if not key.startswith("_") and isinstance(value, (str, int, bool, bytes))
        } if type_obj is not None else {}
        return base

    async def send_dice(
        self,
        *,
        chat: str,
        emoticon: str = "🎲",
        reply_to: int | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        value = (emoticon or "").strip() if isinstance(emoticon, str) else ""
        if value not in DICE_EMOJIS:
            raise ValidationError(
                "ایموجی تاس نامعتبر است.",
                hint="مقادیر مجاز: " + "، ".join(sorted(DICE_EMOJIS)),
            )
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        client = await self._client()
        entity = await resolve_entity(client, chat)
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.SendMediaRequest(
            peer=peer,
            media=types.InputMediaDice(emoticon=value),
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
        return {"chat": chat, "dice": {"emoticon": value}, "message": message}

    async def play_game(self, *, chat: str, message_id: int) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.GetBotCallbackAnswerRequest(
                peer=peer, msg_id=message_id, game=True
            )
        )
        url = getattr(result, "url", None)
        return {
            "chat": chat,
            "message_id": message_id,
            "game": True,
            "url": url,
            "has_url": bool(url),
            "answer": getattr(result, "message", None),
            "alert": bool(getattr(result, "alert", False)),
        }
