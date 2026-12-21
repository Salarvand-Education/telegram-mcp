"""Chat folder tools."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from pydantic import Field

from ..services.folders import FoldersService
from .common import ChatArg, LimitArg, OffsetArg, tool


def register_folder_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = FoldersService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "list_folders",
        (
            "پوشه‌های سفارشی چت تلگرام را با صفحه‌بندی برمی‌گرداند: شناسه، عنوان، ایموجی و "
            "شمارش چت‌های پین/شامل/حذف‌شده هر پوشه. برای صفحه بعد، next_offset را به offset بدهید."
        ),
    )
    async def list_folders(
        limit: LimitArg = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد پوشه‌های صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_folders(limit=limit, offset=offset)

    tools["list_folders"] = list_folders

    @tool(
        server,
        "get_folder_chats",
        "گفتگوهای داخل یک پوشه سفارشی را با صفحه‌بندی برمی‌گرداند. می‌توان با chat_type، pinned_only و unread_only فیلتر کرد و صفحه بعد را با next_offset_id گرفت.",
    )
    async def get_folder_chats(
        folder_id: Annotated[int, Field(ge=0, description="شناسه پوشه از list_folders.")],
        limit: LimitArg = 20,
        offset_id: OffsetArg = 0,
        chat_type: Annotated[
            Literal["all", "private", "group", "supergroup", "channel"],
            Field(description="نوع چت: all، private، group، supergroup یا channel."),
        ] = "all",
        pinned_only: Annotated[bool, Field(description="فقط گفتگوهای پین‌شده.")] = False,
        unread_only: Annotated[bool, Field(description="فقط گفتگوهای دارای پیام خوانده‌نشده.")] = False,
    ) -> dict[str, Any]:
        return await service.get_folder_chats(
            folder_id=folder_id,
            limit=limit,
            offset_id=offset_id,
            chat_type=chat_type,
            pinned_only=pinned_only,
            unread_only=unread_only,
        )

    tools["get_folder_chats"] = get_folder_chats

    @tool(
        server,
        "get_folder_messages",
        "آخرین پیام‌های همه گفتگوهای یک پوشه سفارشی را به ترتیب جدیدترین برمی‌گرداند. برای صفحه بعد، next_offset را به offset بدهید.",
    )
    async def get_folder_messages(
        folder_id: Annotated[int, Field(ge=0, description="شناسه پوشه از list_folders.")],
        limit: LimitArg = 20,
        offset: Annotated[int, Field(ge=0, description="تعداد پیام‌های صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.get_folder_messages(folder_id=folder_id, limit=limit, offset=offset)

    tools["get_folder_messages"] = get_folder_messages

    @tool(
        server,
        "unarchive_chat",
        "یک گفتگو را از آرشیو خارج می‌کند (معادل archive_chat با archived=false، با نام خواناتر).",
    )
    async def unarchive_chat(chat: ChatArg) -> dict[str, Any]:
        return await service.unarchive_chat(chat=chat)

    tools["unarchive_chat"] = unarchive_chat

    return tools
