"""Chat and user discovery tools."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from pydantic import Field

from ..services.chats import ChatsService
from ..services.users import UsersService
from .common import ChatArg, LimitArg, OffsetArg, QueryArg, UserArg, tool


def register_chat_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    chats = ChatsService(manager)
    users = UsersService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "list_chats",
        (
            "لیست گفتگوهای حساب تلگرام را برمی‌گرداند: خصوصی، گروه، سوپرگروه و کانال. "
            "با archived می‌توان آرشیو یا غیرآرشیو را فیلتر کرد و با pinned_only و unread_only "
            "فقط گفتگوهای پین‌شده یا دارای پیام خوانده‌نشده را گرفت. خروجی شامل chat_id، نام، "
            "نوع، تعداد خوانده‌نشده‌ها و خلاصه آخرین پیام است."
        ),
    )
    async def list_chats(
        chat_type: Annotated[
            Literal["all", "private", "group", "supergroup", "channel"],
            Field(description="نوع چت: all (همه)، private (خصوصی/ربات)، group (گروه معمولی)، supergroup یا channel."),
        ] = "all",
        archived: Annotated[
            bool | None,
            Field(description="true فقط آرشیو، false فقط غیرآرشیو، null هر دو."),
        ] = None,
        pinned_only: Annotated[bool, Field(description="فقط گفتگوهای پین‌شده.")] = False,
        unread_only: Annotated[bool, Field(description="فقط گفتگوهای دارای پیام خوانده‌نشده.")] = False,
        limit: LimitArg = 20,
        offset_id: OffsetArg = 0,
        folder_id: Annotated[
            int | None,
            Field(ge=0, description="شناسه پوشه سفارشی تلگرام (اختیاری). اگر بدهید، archived نادیده گرفته می‌شود."),
        ] = None,
    ) -> dict[str, Any]:
        return await chats.list_chats(
            chat_type=chat_type,
            archived=archived,
            pinned_only=pinned_only,
            unread_only=unread_only,
            limit=limit,
            offset_id=offset_id,
            folder_id=folder_id,
        )

    tools["list_chats"] = list_chats

    @tool(
        server,
        "search_chats",
        "در نام، عنوان و نام کاربری گفتگوهای تلگرام جستجو می‌کند و chat_id و اطلاعات خلاصه هر chat را برمی‌گرداند.",
    )
    async def search_chats(
        query: QueryArg,
        limit: Annotated[int, Field(ge=1, le=50, description="حداکثر تعداد نتیجه (1 تا 50).")] = 20,
        archived: Annotated[bool | None, Field(description="true فقط آرشیو، false فقط غیرآرشیو، null هر دو.")] = None,
        offset: Annotated[int, Field(ge=0, description="تعداد نتایج صفحه قبل؛ برای صفحه بعد از next_offset استفاده کنید.")] = 0,
    ) -> dict[str, Any]:
        return await chats.search_chats(query=query, limit=limit, archived=archived, offset=offset)

    tools["search_chats"] = search_chats

    @tool(
        server,
        "get_chat_info",
        "اطلاعات کامل یک چت، گروه، سوپرگروه، کانال یا کاربر را برمی‌گرداند: عنوان، نام کاربری، توضیحات، تعداد اعضا، نوع و دسترسی‌ها.",
    )
    async def get_chat_info(chat: ChatArg) -> dict[str, Any]:
        return await chats.get_chat_info(chat=chat)

    tools["get_chat_info"] = get_chat_info

    @tool(
        server,
        "archive_chat",
        "یک گفتگو را آرشیو یا از آرشیو خارج می‌کند (archived=true آرشیو، archived=false خروج از آرشیو).",
    )
    async def archive_chat(
        chat: ChatArg,
        archived: Annotated[bool, Field(description="true برای آرشیو، false برای خارج کردن از آرشیو.")] = True,
    ) -> dict[str, Any]:
        return await chats.archive_chat(chat=chat, archived=archived)

    tools["archive_chat"] = archive_chat

    @tool(
        server,
        "pin_chat",
        "گفتگو را در بالای لیست چت‌ها پین یا از پین خارج می‌کند (pinned=false برای unpin).",
    )
    async def pin_chat(
        chat: ChatArg,
        pinned: Annotated[bool, Field(description="true برای پین کردن، false برای برداشتن پین.")] = True,
    ) -> dict[str, Any]:
        return await chats.pin_chat(chat=chat, pinned=pinned)

    tools["pin_chat"] = pin_chat

    @tool(
        server,
        "mark_chat_unread",
        "یک گفتگو را به صورت خوانده‌نشده علامت می‌زند یا علامت خوانده‌نشده را برمی‌دارد.",
    )
    async def mark_chat_unread(
        chat: ChatArg,
        unread: Annotated[bool, Field(description="true برای علامت خوانده‌نشده، false برای برداشتن علامت.")] = True,
    ) -> dict[str, Any]:
        return await chats.mark_chat_unread(chat=chat, unread=unread)

    tools["mark_chat_unread"] = mark_chat_unread

    @tool(
        server,
        "search_users",
        "کاربران تلگرام (مخاطبین و نتایج سراسری تلگرام) را با نام، نام کاربری یا عبارت دلخواه جستجو می‌کند.",
    )
    async def search_users(
        query: QueryArg,
        limit: Annotated[int, Field(ge=1, le=50, description="حداکثر تعداد نتیجه (1 تا 50).")] = 20,
        offset: Annotated[int, Field(ge=0, description="تعداد نتایج صفحه قبل؛ برای صفحه بعد از next_offset استفاده کنید.")] = 0,
    ) -> dict[str, Any]:
        return await users.search_users(query=query, limit=limit, offset=offset)

    tools["search_users"] = search_users

    @tool(
        server,
        "get_user_info",
        "اطلاعات کامل یک کاربر تلگرام را برمی‌گرداند: نام، نام کاربری، شماره تلفن در دسترس، بیوگرافی، وضعیت آنلاین و تعداد چت‌های مشترک.",
    )
    async def get_user_info(user: UserArg) -> dict[str, Any]:
        return await users.get_user_info(user=user)

    tools["get_user_info"] = get_user_info

    return tools
