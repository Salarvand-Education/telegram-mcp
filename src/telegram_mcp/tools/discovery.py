"""Search/discovery and message export tools."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.messages_extra import MessagesExtraService
from ..services.users import UsersService
from .common import (
    ChatArg,
    IsoDateArg,
    LimitArg,
    MessageIdArg,
    OffsetArg,
    QueryArg,
    UserArg,
    tool,
)


def register_discovery_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    users = UsersService(manager)
    messages = MessagesExtraService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "search_public",
        (
            "جستجوی عمومی تلگرام برای کاربران، گروه‌ها و کانال‌های عمومی. نتایج شامل نوع (کاربر یا چت)، "
            "نام کاربری، عنوان و شناسه هستند و با offset و next_offset صفحه‌بندی می‌شوند."
        ),
    )
    async def search_public(
        query: QueryArg,
        limit: Annotated[int, Field(ge=1, le=50, description="حداکثر تعداد نتیجه (1 تا 50).")] = 20,
        offset: Annotated[int, Field(ge=0, description="تعداد نتایج صفحه قبل؛ برای صفحه اول 0.")] = 0,
        include_broadcasts: Annotated[
            bool | None,
            Field(description="فیلتر کانال‌های پخش: true فقط پخش، false بدون پخش، null بدون فیلتر."),
        ] = None,
        include_bots: Annotated[
            bool | None,
            Field(description="فیلتر ربات‌ها: true فقط ربات، false بدون ربات، null بدون فیلتر."),
        ] = None,
    ) -> dict[str, Any]:
        return await users.search_public(
            query=query,
            limit=limit,
            offset=offset,
            include_broadcasts=include_broadcasts,
            include_bots=include_bots,
        )

    tools["search_public"] = search_public

    @tool(
        server,
        "search_chat_messages",
        (
            "جستجوی پیام در یک چت مشخص با فیلتر نوع رسانه (متن، عکس، ویدیو، فایل، آهنگ، ویس، گیف، لینک، موقعیت، "
            "پیام سنجاق‌شده یا عکس چت)، بازه تاریخ، فرستنده و صفحه‌بندی offset_id."
        ),
    )
    async def search_chat_messages(
        chat: ChatArg,
        query: Annotated[str | None, Field(max_length=200, description="عبارت جستجو در متن پیام (اختیاری).")] = None,
        media_type: Annotated[
            str,
            Field(description="نوع رسانه: all، photo، video، document، audio، music، voice، round_voice، gif، link، url، geo، location، pinned یا chat_photos."),
        ] = "all",
        min_date: IsoDateArg = None,
        max_date: IsoDateArg = None,
        from_user: Annotated[str | None, Field(description="فقط پیام‌های این فرستنده (آیدی یا @username)؛ اختیاری.")] = None,
        limit: LimitArg = 20,
        offset_id: OffsetArg = 0,
    ) -> dict[str, Any]:
        return await messages.search_chat_messages(
            chat=chat,
            query=query,
            media_type=media_type,
            min_date=min_date,
            max_date=max_date,
            from_user=from_user,
            limit=limit,
            offset_id=offset_id,
        )

    tools["search_chat_messages"] = search_chat_messages

    @tool(
        server,
        "get_link_preview",
        "پیش‌نمایش لینک (Web Page) یک پیام را برمی‌گرداند: آدرس، عنوان، توضیح، نام سایت و آدرس نمایشی. اگر پیام پیش‌نمایش نداشته باشد has_preview=false است.",
    )
    async def get_link_preview(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await messages.get_link_preview(chat=chat, message_id=message_id)

    tools["get_link_preview"] = get_link_preview

    @tool(
        server,
        "translate_message",
        "متن یک پیام مشخص را با سرویس ترجمه تلگرام به زبان مقصد ترجمه می‌کند. to_lang کد زبان است؛ نمونه: fa، en، ar.",
    )
    async def translate_message(
        chat: ChatArg,
        message_id: MessageIdArg,
        to_lang: Annotated[str, Field(min_length=2, max_length=16, description="کد زبان مقصد؛ نمونه: fa یا en.")],
    ) -> dict[str, Any]:
        return await messages.translate_message(chat=chat, message_id=message_id, to_lang=to_lang)

    tools["translate_message"] = translate_message

    @tool(
        server,
        "export_chat_history",
        (
            "تاریخچه یک چت را تا سقف تعداد مشخص (1 تا 5000 پیام) به صورت فایل JSON روی دیسک سرور ذخیره می‌کند. "
            "فایل داخل پوشه downloads/exports ساخته می‌شود و مسیر، حجم و تعداد پیام‌ها برگردانده می‌شود."
        ),
    )
    async def export_chat_history(
        chat: ChatArg,
        limit: Annotated[int, Field(ge=1, le=5000, description="حداکثر تعداد پیام برای خروجی (1 تا 5000).")] = 1000,
        filename: Annotated[str | None, Field(max_length=120, description="نام فایل خروجی بدون مسیر (اختیاری)؛ پسوند json اضافه می‌شود.")] = None,
    ) -> dict[str, Any]:
        return await messages.export_chat_history(chat=chat, limit=limit, filename=filename)

    tools["export_chat_history"] = export_chat_history

    return tools
