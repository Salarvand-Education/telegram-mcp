"""Shared validation and Telethon resolution helpers for services."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from telethon import utils
from telethon.tl import types

from ..errors import ChatNotFoundError, TelegramMCPError, ValidationError
from ..serializers import serialize_message

_INT_RE = re.compile(r"^-?\d+$")


def normalize_ref(ref: str | int) -> str | int:
    """Turn numeric strings into integers; keep usernames and links as strings."""

    if isinstance(ref, bool):
        raise ValidationError("شناسه چت نامعتبر است.")
    if isinstance(ref, int):
        return ref
    if not isinstance(ref, str):
        raise ValidationError("شناسه چت باید عدد یا متن باشد.")
    value = ref.strip()
    if not value:
        raise ValidationError("شناسه چت خالی است.")
    if _INT_RE.match(value):
        return int(value)
    return value


def validate_limit(limit: int, *, name: str = "limit", maximum: int = 100) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > maximum:
        raise ValidationError(f"مقدار {name} باید بین 1 تا {maximum} باشد.")
    return limit


def validate_message_ids(message_ids: list[int] | int) -> list[int]:
    if isinstance(message_ids, int) and not isinstance(message_ids, bool):
        values = [message_ids]
    elif isinstance(message_ids, (list, tuple)):
        values = list(message_ids)
    else:
        raise ValidationError("شناسه پیام باید عدد یا لیست اعداد باشد.")
    if not values:
        raise ValidationError("حداقل یک شناسه پیام لازم است.")
    for value in values:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValidationError("شناسه پیام باید عدد صحیح مثبت باشد.")
    return values


def parse_iso_datetime(value: str | datetime, *, field_name: str) -> datetime:
    """Parse an ISO-8601 date/time. Naive values are treated as UTC."""

    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValidationError(
                f"مقدار {field_name} باید تاریخ و زمان معتبر ISO-8601 باشد.",
                hint="نمونه: 2026-12-20T18:30:00+03:30",
            ) from exc
    else:
        raise ValidationError(f"مقدار {field_name} باید تاریخ و زمان معتبر ISO-8601 باشد.")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_schedule(value: str | datetime | None) -> datetime | None:
    """Parse a scheduled send time and require a near-future timestamp."""

    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    parsed = parse_iso_datetime(value, field_name="schedule_date")
    if parsed <= datetime.now(timezone.utc) + timedelta(seconds=1):
        raise ValidationError(
            "زمان ارسال زمان‌بندی‌شده باید در آینده باشد.",
            hint="schedule_date را با منطقه زمانی درست بفرستید؛ نمونه: 2026-12-21T09:00:00+03:30",
        )
    return parsed


async def resolve_entity(client: Any, ref: str | int) -> Any:
    """Resolve a chat reference and return a Persian error when not found."""

    value = normalize_ref(ref)
    try:
        entity = await client.get_entity(value)
    except (ValueError, TypeError) as exc:
        raise ChatNotFoundError(ref) from exc
    except Exception as exc:
        if type(exc).__name__ in {
            "PeerIdInvalidError",
            "UsernameNotOccupiedError",
            "UsernameInvalidError",
            "ChannelInvalidError",
            "ChatInvalidError",
            "InputUserDeactivatedError",
        }:
            raise ChatNotFoundError(ref) from exc
        raise
    if entity is None:
        raise ChatNotFoundError(ref)
    return entity


async def resolve_input_peer(client: Any, ref: str | int) -> Any:
    """Resolve a chat reference to an InputPeer for raw requests."""

    value = normalize_ref(ref)
    try:
        peer = await client.get_input_entity(value)
    except (ValueError, TypeError) as exc:
        raise ChatNotFoundError(ref) from exc
    except Exception as exc:
        if type(exc).__name__ in {
            "PeerIdInvalidError",
            "UsernameNotOccupiedError",
            "UsernameInvalidError",
            "ChannelInvalidError",
            "ChatInvalidError",
        }:
            raise ChatNotFoundError(ref) from exc
        raise
    if peer is None:
        raise ChatNotFoundError(ref)
    return peer


def input_user(entity: Any) -> Any:
    try:
        return utils.get_input_user(entity)
    except Exception as exc:
        raise ValidationError("شناسه داده‌شده مربوط به یک کاربر تلگرام نیست.") from exc


def require_channel(entity: Any, ref: Any = None) -> Any:
    """Return an InputChannel for a Channel/supergroup, or raise."""

    if isinstance(entity, types.Channel) or "Channel" in type(entity).__name__:
        try:
            return utils.get_input_channel(entity)
        except Exception as exc:
            raise ValidationError("تبدیل کانال به شناسه ورودی ناموفق بود.") from exc
    suffix = f": {ref}" if ref is not None else ""
    raise ValidationError(
        f"این عملیات فقط برای کانال یا سوپرگروه ممکن است{suffix}.",
        hint="برای گروه‌های معمولی از ابزارهای مخصوص همان گروه استفاده کنید.",
    )


def is_broadcast_channel(entity: Any) -> bool:
    return (
        isinstance(entity, types.Channel) or "Channel" in type(entity).__name__
    ) and bool(getattr(entity, "broadcast", False))


async def resolve_users(client: Any, user_ids: list[str | int]) -> list[Any]:
    if not user_ids:
        raise ValidationError("حداقل یک کاربر لازم است.")
    entities = []
    for item in user_ids:
        entity = await resolve_entity(client, item)
        if not (isinstance(entity, types.User) or "User" in type(entity).__name__):
            raise ValidationError(f"شناسه {item} مربوط به کاربر نیست.")
        entities.append(entity)
    return entities


def first_chat(result: Any) -> Any:
    """Extract the created/joined chat from an Updates-like result."""

    chats = getattr(result, "chats", None) or []
    for chat in chats:
        name = type(chat).__name__
        if name in {"Chat", "Channel", "ChatForbidden", "ChannelForbidden"}:
            return chat
    if chats:
        return chats[0]
    if hasattr(result, "title") and hasattr(result, "id"):
        return result
    return None


def resolve_sent_message(client: Any, result: Any, entity: Any) -> Any:
    """Best-effort extraction of the sent Message from a raw request result."""

    if result is None:
        return None
    if hasattr(result, "id") and hasattr(result, "peer_id") and not hasattr(result, "updates"):
        return result
    getter = getattr(client, "_get_response_message", None)
    if callable(getter):
        try:
            message = getter(None, result, entity)
        except Exception:
            message = None
        if message is not None:
            return message
    return None


async def serialize_raw_send(
    client: Any,
    result: Any,
    entity: Any,
    *,
    chat_ref: str | int,
    scheduled: bool = False,
) -> dict[str, Any]:
    """Return the sent message as JSON, with a safe fallback for Updates."""

    message = resolve_sent_message(client, result, entity)
    if message is None and not scheduled:
        try:
            latest = await client.get_messages(entity, limit=1)
            if latest:
                message = latest[0]
        except TelegramMCPError:
            raise
        except Exception:
            message = None
    if message is not None:
        return serialize_message(message, entity)
    return {
        "sent": True,
        "chat": str(chat_ref),
        "scheduled": scheduled,
        "raw_result_type": type(result).__name__ if result is not None else None,
    }
