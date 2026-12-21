"""Bot interaction tools: commands, inline queries, buttons, dice and games."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.bots import BotsService
from .common import (
    ChatArg,
    MessageIdArg,
    ReplyToArg,
    SilentArg,
    UserArg,
    tool,
)


def register_bot_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = BotsService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "get_bot_commands",
        "فهرست دستورهای (commands) یک ربات تلگرام را با توضیح هر دستور برمی‌گرداند. اگر شناسه کاربر ربات نباشد، is_bot=false یا خطای اعتبارسنجی برمی‌گردد.",
    )
    async def get_bot_commands(bot: UserArg) -> dict[str, Any]:
        return await service.get_bot_commands(bot=bot)

    tools["get_bot_commands"] = get_bot_commands

    @tool(
        server,
        "inline_query_bot",
        "جستجوی اینلاین در یک ربات (inline query) را انجام می‌دهد و نتایج را با عنوان، توضیح، لینک و پیام پیشنهادی برمی‌گرداند. با chat مشخص می‌کنید نتیجه در چه چتی استفاده می‌شود و با offset صفحه بعد را می‌گیرید.",
    )
    async def inline_query_bot(
        bot: UserArg,
        query: Annotated[str, Field(max_length=256, description="عبارت جستجوی اینلاین؛ می‌تواند خالی باشد.")] = "",
        chat: Annotated[str | None, Field(description="چت مقصد که نتیجه در آن استفاده می‌شود (اختیاری؛ پیش‌فرض Saved Messages).")] = None,
        offset: Annotated[str, Field(description="مقدار next_offset صفحه قبل؛ برای صفحه اول رشته خالی.")] = "",
    ) -> dict[str, Any]:
        return await service.inline_query_bot(
            bot=bot, query=query, chat=chat, offset=offset
        )

    tools["inline_query_bot"] = inline_query_bot

    @tool(
        server,
        "click_message_button",
        (
            "روی یک دکمه پیام (ردیف و ستون مشخص) کلیک می‌کند و نتیجه را بر اساس نوع دکمه برمی‌گرداند: "
            "کالبک (پاسخ ربات)، لینک خروجی (url)، وب‌ویو (webview)، سوییچ اینلاین (query و نتایج اینلاین در صورت وجود ربات)، کپی متن، بازی یا خرید."
        ),
    )
    async def click_message_button(
        chat: ChatArg,
        message_id: MessageIdArg,
        row: Annotated[int, Field(ge=0, description="شماره ردیف دکمه از صفر.")] = 0,
        column: Annotated[int, Field(ge=0, description="شماره ستون دکمه از صفر.")] = 0,
    ) -> dict[str, Any]:
        return await service.click_message_button(
            chat=chat, message_id=message_id, row=row, column=column
        )

    tools["click_message_button"] = click_message_button

    @tool(
        server,
        "send_dice",
        "یک تاس یا ایموجی بازی تلگرام را به چت می‌فرستد. ایموجی‌های مجاز: 🎲 (تاس)، 🎯 (دارت)، 🏀، ⚽، 🎳، 🎰.",
    )
    async def send_dice(
        chat: ChatArg,
        emoticon: Annotated[str, Field(max_length=8, description="ایموجی تاس یا بازی؛ پیش‌فرض 🎲.")] = "🎲",
        reply_to: ReplyToArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await service.send_dice(
            chat=chat, emoticon=emoticon, reply_to=reply_to, silent=silent
        )

    tools["send_dice"] = send_dice

    @tool(
        server,
        "play_game",
        "دکمه بازی (Play Game) یک پیام ربات را می‌زند و لینک بازی یا پاسخ ربات را برمی‌گرداند.",
    )
    async def play_game(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await service.play_game(chat=chat, message_id=message_id)

    tools["play_game"] = play_game

    return tools
