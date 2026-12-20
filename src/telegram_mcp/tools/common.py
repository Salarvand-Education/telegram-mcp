"""Shared helpers for MCP tool registration and JSON responses.

Tool modules do not use ``from __future__ import annotations``: annotations are
real objects, so the MCP SDK can build the JSON schema from the wrapped
function signature without evaluating strings in another module's namespace.
"""

import json
import logging
from collections.abc import Callable
from datetime import date, datetime, time
from enum import Enum
from pathlib import Path
from typing import Annotated, Any
from functools import wraps

from mcp.server import MCPServer
from pydantic import Field

from ..errors import TelegramMCPError, translate_error

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Reusable parameter annotations (Persian descriptions become tool schema docs)
# ---------------------------------------------------------------------------
ChatArg = Annotated[
    str,
    Field(
        description=(
            "شناسه چت: آیدی عددی (مثل -1001234567890)، @username، لینک t.me/username "
            "یا 'me' برای Saved Messages."
        )
    ),
]
ChannelArg = Annotated[
    str,
    Field(description="شناسه کانال پخش: آیدی عددی، @username یا لینک t.me/username."),
]
UserArg = Annotated[
    str,
    Field(description="شناسه کاربر: آیدی عددی، @username یا شماره تلفن ذخیره‌شده."),
]
UserIdArg = Annotated[
    str,
    Field(description="شناسه کاربر: آیدی عددی یا @username."),
]
UserIdListArg = Annotated[
    list[str],
    Field(min_length=1, description="لیست شناسه کاربران (آیدی عددی یا @username)."),
]
MessageIdArg = Annotated[
    int,
    Field(gt=0, description="شناسه عددی پیام در همان چت."),
]
MessageIdsArg = Annotated[
    list[int],
    Field(min_length=1, max_length=100, description="لیست شناسه‌های عددی پیام‌ها (حداکثر 100)."),
]
OptionalMessageIdArg = Annotated[
    int | None,
    Field(gt=0, description="شناسه پیام؛ خالی بگذارید تا همه پیام‌ها/آخرین پیام علامت بخورد."),
]
LimitArg = Annotated[
    int,
    Field(ge=1, le=100, description="حداکثر تعداد نتیجه (1 تا 100)."),
]
Limit200Arg = Annotated[
    int,
    Field(ge=1, le=200, description="حداکثر تعداد نتیجه (1 تا 200)."),
]
OffsetArg = Annotated[
    int,
    Field(ge=0, description="شناسه پیام شروع صفحه بعد؛ از next_offset_id خروجی قبلی استفاده کنید."),
]
ReplyToArg = Annotated[
    int | None,
    Field(gt=0, description="شناسه پیامی که این پیام به آن پاسخ (ریپلای) می‌شود."),
]
ParseModeArg = Annotated[
    str | None,
    Field(description="قالب متن: html یا md (markdown). خالی یعنی متن ساده."),
]
ScheduleArg = Annotated[
    str | None,
    Field(
        description=(
            "زمان ارسال زمان‌بندی‌شده به فرمت ISO-8601 همراه منطقه زمانی؛ "
            "نمونه: 2026-12-21T09:30:00+03:30. خالی یعنی ارسال فوری."
        )
    ),
]
SilentArg = Annotated[
    bool,
    Field(description="ارسال بی‌صدا و بدون نوتیفیکیشن برای اعضای چت."),
]
IsoDateArg = Annotated[
    str | None,
    Field(description="تاریخ و زمان ISO-8601؛ نمونه: 2026-12-20T00:00:00+03:30."),
]
QueryArg = Annotated[
    str,
    Field(min_length=1, max_length=200, description="عبارت جستجو."),
]
FileArg = Annotated[
    str,
    Field(description="مسیر فایل روی همان ماشینی که سرور MCP اجرا می‌شود (مطلق یا نسبی)."),
]
CaptionArg = Annotated[
    str | None,
    Field(max_length=1024, description="کپشن اختیاری همراه رسانه (حداکثر 1024 کاراکتر)."),
]
TextArg = Annotated[
    str,
    Field(min_length=1, max_length=4096, description="متن پیام (حداکثر 4096 کاراکتر)."),
]
ButtonRowsArg = Annotated[
    list[list[dict[str, Any]]],
    Field(
        min_length=1,
        description=(
            "دکمه‌های شیشه‌ای به صورت ردیف‌های JSON. هر دکمه یک شیء با فیلد text و "
            "دقیقاً یکی از فیلدهای url (برای لینک) یا data (برای کالبک، حداکثر 64 بایت) است. "
            "نمونه: [[{\"text\":\"سایت\",\"url\":\"https://example.com\"}],"
            " [{\"text\":\"تایید\",\"data\":\"yes\"}]]"
        ),
    ),
]
DocumentIdArg = Annotated[
    str | int,
    Field(description="شناسه عددی سند استیکر یا گیف؛ به صورت رشته از خروجی لیست کپی کنید."),
]
AccessHashArg = Annotated[
    str | int,
    Field(description="مقدار access_hash همان سند؛ به صورت رشته از خروجی لیست کپی کنید."),
]
FileReferenceArg = Annotated[
    str | None,
    Field(description="مقدار file_reference (Base64) از خروجی لیست؛ در صورت نبود، خالی بگذارید."),
]


# ---------------------------------------------------------------------------
# JSON envelope
# ---------------------------------------------------------------------------
def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (set, frozenset)):
        return sorted(value, key=str)
    return str(value)


def json_ok(data: Any) -> str:
    """Return a clean success envelope: {"ok": true, "data": ...}."""

    return json.dumps({"ok": True, "data": data}, ensure_ascii=False, default=_json_default)


def json_error(error: TelegramMCPError) -> str:
    """Return a clean error envelope with a Persian message."""

    return json.dumps({"ok": False, "error": error.to_dict()}, ensure_ascii=False)


def tool(server: MCPServer, name: str, description: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register an async tool that always returns clean JSON and Persian errors."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @server.tool(name=name, description=description, structured_output=False)
        @wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> str:
            try:
                data = await fn(*args, **kwargs)
                return json_ok(data)
            except Exception as exc:
                error = translate_error(exc)
                if error.code == "INTERNAL_ERROR":
                    logger.error("Tool %s failed with %s", name, type(exc).__name__)
                else:
                    logger.debug("Tool %s returned error %s", name, error.code)
                return json_error(error)

        # The outer function returns a JSON string, so tell the SDK that.
        wrapper.__annotations__ = {**getattr(fn, "__annotations__", {}), "return": str}
        return wrapper

    return decorator
