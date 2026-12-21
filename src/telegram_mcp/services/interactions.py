"""Polls, inline buttons and reactions."""

from __future__ import annotations

import secrets
from typing import Any

from telethon import functions, types

from ..errors import MessageNotFoundError, ValidationError
from ..serializers import iso, peer_id, serialize_chat, serialize_reactions, serialize_user
from .base import BaseService
from .common import (
    parse_schedule,
    resolve_entity,
    resolve_input_peer,
    serialize_raw_send,
    validate_message_ids,
)


class InteractionsService(BaseService):
    async def create_poll(
        self,
        *,
        chat: str,
        question: str,
        options: list[str],
        is_anonymous: bool = True,
        allows_multiple_answers: bool = False,
        quiz_mode: bool = False,
        correct_option_index: int | None = None,
        is_closed: bool = False,
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        clean_question = (question or "").strip() if isinstance(question, str) else ""
        if not clean_question:
            raise ValidationError("متن نظرسنجی نمی‌تواند خالی باشد.")
        if len(clean_question) > 300:
            raise ValidationError("متن نظرسنجی بیشتر از 300 کاراکتر است.")

        if not isinstance(options, list) or not 2 <= len(options) <= 10:
            raise ValidationError("نظرسنجی باید بین 2 تا 10 گزینه داشته باشد.")
        cleaned_options: list[str] = []
        seen: set[str] = set()
        for index, option in enumerate(options):
            if not isinstance(option, str) or not option.strip():
                raise ValidationError(f"گزینه شماره {index} خالی است.")
            text = option.strip()
            if len(text) > 100:
                raise ValidationError(f"گزینه شماره {index} بیشتر از 100 کاراکتر است.")
            key = text.casefold()
            if key in seen:
                raise ValidationError("گزینه‌های نظرسنجی نباید تکراری باشند.")
            seen.add(key)
            cleaned_options.append(text)

        if quiz_mode:
            if correct_option_index is None:
                raise ValidationError(
                    "برای نظرسنجی آزمونی، شماره گزینه صحیح (correct_option_index) لازم است."
                )
            if isinstance(correct_option_index, bool) or not isinstance(correct_option_index, int):
                raise ValidationError("شماره گزینه صحیح باید عدد صحیح باشد.")
            if not 0 <= correct_option_index < len(cleaned_options):
                raise ValidationError(
                    "شماره گزینه صحیح خارج از محدوده گزینه‌ها است.",
                    hint="شماره گزینه‌ها از صفر شروع می‌شود؛ برای 2 گزینه: 0 یا 1.",
                )
        elif correct_option_index is not None:
            raise ValidationError("correct_option_index فقط برای نظرسنجی آزمونی (quiz_mode) مجاز است.")

        if is_closed:
            raise ValidationError("ساخت نظرسنجی بسته پشتیبانی نمی‌شود؛ نظرسنجی همیشه باز ساخته می‌شود.")

        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        schedule = parse_schedule(schedule_date)

        answers = [
            types.PollAnswer(
                text=types.TextWithEntities(text=text, entities=[]),
                option=bytes([index]),
            )
            for index, text in enumerate(cleaned_options)
        ]
        poll = types.Poll(
            id=0,
            question=types.TextWithEntities(text=clean_question, entities=[]),
            answers=answers,
            hash=0,
            public_voters=not bool(is_anonymous),
            multiple_choice=bool(allows_multiple_answers),
            quiz=bool(quiz_mode),
            closed=False,
        )
        media = types.InputMediaPoll(
            poll=poll,
            correct_answers=[correct_option_index] if quiz_mode and correct_option_index is not None else None,
        )

        client = await self._client()
        entity = await resolve_entity(client, chat)
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.SendMediaRequest(
            peer=peer,
            media=media,
            message="",
            reply_to=types.InputReplyToMessage(reply_to_msg_id=reply_to) if reply_to is not None else None,
            random_id=secrets.randbits(63),
            silent=bool(silent) or None,
            schedule_date=schedule,
        )
        result = await client(request)
        message = await serialize_raw_send(
            client, result, entity, chat_ref=chat, scheduled=schedule is not None
        )
        return {
            "scheduled": schedule is not None,
            "message": message,
            "poll": {
                "question": clean_question,
                "options": cleaned_options,
                "is_anonymous": bool(is_anonymous),
                "allows_multiple_answers": bool(allows_multiple_answers),
                "is_quiz": bool(quiz_mode),
                "correct_option_index": correct_option_index if quiz_mode else None,
            },
        }

    async def vote_poll(
        self, *, chat: str, message_id: int, options: list[int]
    ) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        if not isinstance(options, list):
            raise ValidationError("گزینه‌های رأی باید لیست باشند.")
        if len(options) > 10:
            raise ValidationError("تعداد گزینه‌های رأی بیشتر از حد مجاز است.")
        seen: set[int] = set()
        for option in options:
            if isinstance(option, bool) or not isinstance(option, int) or not 0 <= option <= 9:
                raise ValidationError(
                    "شماره گزینه رأی باید بین 0 تا 9 باشد.",
                    hint="شماره گزینه‌ها از صفر شروع می‌شود.",
                )
            if option in seen:
                raise ValidationError("گزینه‌های رأی نباید تکراری باشند.")
            seen.add(option)

        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        await client(
            functions.messages.SendVoteRequest(
                peer=peer,
                msg_id=message_id,
                options=[bytes([option]) for option in options],
            )
        )
        return {
            "chat": chat,
            "message_id": message_id,
            "options": list(options),
            "voted": len(options) > 0,
            "note": "برای برداشتن رأی، لیست خالی بفرستید." if not options else None,
        }

    async def react_to_message(
        self, *, chat: str, message_id: int, emoji: str | None = None, big: bool = False
    ) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        clean_emoji: str | None = None
        if emoji is not None:
            if not isinstance(emoji, str):
                raise ValidationError("ری‌اکشن باید متن ایموجی باشد.")
            clean_emoji = emoji.strip() or None
            if clean_emoji is not None and len(clean_emoji) > 32:
                raise ValidationError("مقدار ری‌اکشن بیش از حد طولانی است.")

        reaction = [types.ReactionEmoji(emoticon=clean_emoji)] if clean_emoji is not None else []
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        await client(
            functions.messages.SendReactionRequest(
                peer=peer,
                msg_id=message_id,
                reaction=reaction,
                big=bool(big),
            )
        )
        return {
            "chat": chat,
            "message_id": message_id,
            "reaction": clean_emoji,
            "removed": clean_emoji is None,
        }

    async def get_reactions(self, *, chat: str, message_id: int) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        client = await self._client()
        message = await client.get_messages(chat, ids=message_id)
        if isinstance(message, (list, tuple)):
            message = message[0] if message else None
        if message is None:
            raise MessageNotFoundError(message_id)
        reactions = serialize_reactions(getattr(message, "reactions", None))
        return {
            "chat": chat,
            "message_id": message_id,
            "reactions": reactions,
            "count": len(reactions),
        }

    async def get_reaction_users(
        self,
        *,
        chat: str,
        message_id: int,
        reaction: str | None = None,
        limit: int = 100,
        offset: str | None = None,
    ) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValidationError("محدودیت تعداد کاربران ری‌اکشن باید بین 1 تا 100 باشد.")
        clean_emoji: str | None = None
        if reaction is not None:
            if not isinstance(reaction, str):
                raise ValidationError("ری‌اکشن باید متن ایموجی باشد.")
            clean_emoji = reaction.strip() or None
        reaction_obj = (
            types.ReactionEmoji(emoticon=clean_emoji) if clean_emoji is not None else None
        )
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        result = await client(
            functions.messages.GetMessageReactionsListRequest(
                peer=peer,
                id=message_id,
                reaction=reaction_obj,
                limit=limit,
                offset=(offset or None),
            )
        )
        users_by_id: dict[int, Any] = {}
        for user in getattr(result, "users", None) or []:
            value = peer_id(user)
            if value is not None:
                users_by_id[value] = user
        chats_by_id: dict[int, Any] = {}
        for item in getattr(result, "chats", None) or []:
            value = peer_id(item)
            if value is not None:
                chats_by_id[value] = item
        entries: list[dict[str, Any]] = []
        for item in getattr(result, "reactions", None) or []:
            item_peer = getattr(item, "peer_id", None)
            key = peer_id(item_peer)
            reaction_value = getattr(item, "reaction", None)
            emoji = getattr(reaction_value, "emoticon", None)
            custom_id = getattr(reaction_value, "document_id", None)
            entry: dict[str, Any] = {
                "peer_id": key,
                "date": iso(getattr(item, "date", None)),
                "reaction": emoji if isinstance(emoji, str) else None,
                "custom_emoji_id": str(custom_id) if custom_id is not None else None,
                "big": bool(getattr(item, "big", False)),
                "unread": bool(getattr(item, "unread", False)),
                "my": bool(getattr(item, "my", False)),
            }
            if key is not None:
                if key in users_by_id:
                    entry["user"] = serialize_user(users_by_id[key])
                elif key in chats_by_id:
                    entry["chat"] = serialize_chat(chats_by_id[key])
            entries.append(entry)
        next_offset = getattr(result, "next_offset", None)
        return {
            "chat": chat,
            "message_id": message_id,
            "reaction_filter": clean_emoji,
            "reactions": entries,
            "count": len(entries),
            "total": int(getattr(result, "count", len(entries)) or 0),
            "has_more": next_offset is not None,
            "next_offset": next_offset,
        }

    async def remove_reaction(self, *, chat: str, message_id: int) -> dict[str, Any]:
        message_id = validate_message_ids(message_id)[0]
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        await client(
            functions.messages.SendReactionRequest(
                peer=peer, msg_id=message_id, reaction=[]
            )
        )
        return {"chat": chat, "message_id": message_id, "removed": True}
