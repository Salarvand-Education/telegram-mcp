"""Extra message tools: pinned/global search, read receipts, links, copy, drafts, scheduling and callbacks."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.messages_extra import MessagesExtraService
from .common import (
    ChatArg,
    IsoDateArg,
    LimitArg,
    MessageIdArg,
    MessageIdsArg,
    OffsetArg,
    ParseModeArg,
    QueryArg,
    ReplyToArg,
    ScheduleArg,
    SilentArg,
    TextArg,
    tool,
)


def register_message_extra_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = MessagesExtraService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "get_pinned_messages",
        "پیام‌های سنجاق‌شده (pinned) یک چت را با صفحه‌بندی برمی‌گرداند. برای صفحه بعد، next_offset_id را به offset_id بدهید.",
    )
    async def get_pinned_messages(
        chat: ChatArg,
        limit: LimitArg = 20,
        offset_id: OffsetArg = 0,
    ) -> dict[str, Any]:
        return await service.get_pinned_messages(chat=chat, limit=limit, offset_id=offset_id)

    tools["get_pinned_messages"] = get_pinned_messages

    @tool(
        server,
        "search_global_messages",
        (
            "جستجوی سراسری پیام در همه چت‌های حساب تلگرام. خروجی پیام‌ها و اطلاعات صفحه بعد "
            "(next_offset_rate، next_offset_id، next_offset_peer) را دارد. با media_type نوع رسانه، با min_date/max_date بازه تاریخ، "
            "با only_my_chats محدود کردن به گفتگوهای خود حساب و با folder_id جستجو در یک پوشه را تنظیم کنید."
        ),
    )
    async def search_global_messages(
        query: QueryArg,
        limit: LimitArg = 20,
        offset_rate: Annotated[int, Field(ge=0, description="مقدار next_offset_rate صفحه قبل؛ برای صفحه اول 0.")] = 0,
        offset_id: OffsetArg = 0,
        offset_peer: Annotated[
            str | None,
            Field(description="مقدار next_offset_peer صفحه قبل (آیدی چت یا @username)؛ اختیاری."),
        ] = None,
        min_date: IsoDateArg = None,
        max_date: IsoDateArg = None,
        folder_id: Annotated[
            int | None,
            Field(ge=0, description="محدود کردن جستجو به یک پوشه سفارشی تلگرام (اختیاری)."),
        ] = None,
        media_type: Annotated[
            str,
            Field(description="نوع رسانه: all، photo، video، document، audio، music، voice، round_voice، gif، link، url، geo، location، pinned یا chat_photos."),
        ] = "all",
        only_my_chats: Annotated[
            bool,
            Field(description="true یعنی فقط نتایج گفتگوهایی که در حساب شما وجود دارند (چت‌های من)."),
        ] = False,
    ) -> dict[str, Any]:
        return await service.search_global_messages(
            query=query,
            limit=limit,
            offset_rate=offset_rate,
            offset_id=offset_id,
            offset_peer=offset_peer,
            min_date=min_date,
            max_date=max_date,
            folder_id=folder_id,
            media_type=media_type,
            only_my_chats=only_my_chats,
        )

    tools["search_global_messages"] = search_global_messages

    @tool(
        server,
        "get_message_read_participants",
        (
            "فهرست کاربرانی که یک پیام (مثلاً پست کانال یا پیام گروه) را دیده‌اند را با تاریخ خواندن "
            "برمی‌گرداند. این ابزار فقط وقتی تلگرام اجازه دهد (مثلاً کانال‌ها یا پیام‌های خروجی) کار می‌کند."
        ),
    )
    async def get_message_read_participants(
        chat: ChatArg,
        message_id: MessageIdArg,
        limit: Annotated[int, Field(ge=1, le=200, description="حداکثر تعداد خواننده (1 تا 200).")] = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد خواننده‌های صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.get_message_read_participants(
            chat=chat, message_id=message_id, limit=limit, offset=offset
        )

    tools["get_message_read_participants"] = get_message_read_participants

    @tool(
        server,
        "get_message_link",
        "لینک قابل اشتراک یک پیام را می‌سازد: لینک عمومی t.me برای کانال/گروه دارای username، لینک t.me/c برای کانال خصوصی و لینک tg:// برای گفتگوی خصوصی.",
    )
    async def get_message_link(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await service.get_message_link(chat=chat, message_id=message_id)

    tools["get_message_link"] = get_message_link

    @tool(
        server,
        "copy_message",
        (
            "یک پیام را از یک چت کپی و به صورت پیام جدید در چت دیگر ارسال می‌کند (بدون برچسب فوروارد). "
            "متن و رسانه پیام کپی می‌شود. با caption می‌توان کپشن یا متن جدید داد و با reply_to، "
            "parse_mode، schedule_date و silent ارسال را تنظیم کرد."
        ),
    )
    async def copy_message(
        from_chat: Annotated[str, Field(description="چت مبدأ که پیام در آن است.")],
        message_id: MessageIdArg,
        to_chat: Annotated[str, Field(description="چت مقصد که پیام کپی‌شده به آن فرستاده می‌شود.")],
        caption: Annotated[str | None, Field(max_length=1024, description="متن یا کپشن جایگزین (اختیاری).")] = None,
        reply_to: ReplyToArg = None,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
        link_preview: Annotated[bool, Field(description="نمایش پیش‌نمایش لینک برای پیام متنی.")] = True,
    ) -> dict[str, Any]:
        return await service.copy_message(
            from_chat=from_chat,
            message_id=message_id,
            to_chat=to_chat,
            caption=caption,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
            link_preview=link_preview,
        )

    tools["copy_message"] = copy_message

    @tool(
        server,
        "forward_messages_bulk",
        (
            "فوروارد گروهی از چند چت مبدأ به یک چت مقصد. items لیستی از اشیاء با فیلدهای "
            "from_chat و message_ids است؛ هر مورد در یک درخواست فوروارد می‌شود و می‌توان با "
            "schedule_date همه را زمان‌بندی کرد."
        ),
    )
    async def forward_messages_bulk(
        to_chat: Annotated[str, Field(description="چت مقصد که همه پیام‌ها به آن فوروارد می‌شوند.")],
        items: Annotated[
            list[dict[str, Any]],
            Field(
                min_length=1,
                max_length=50,
                description=(
                    "لیست گروه‌های فوروارد؛ هر مورد: {\"from_chat\": \"@source\", \"message_ids\": [1, 2]}. "
                    "حداکثر 50 مورد."
                ),
            ),
        ],
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await service.forward_messages_bulk(
            to_chat=to_chat, items=items, schedule_date=schedule_date, silent=silent
        )

    tools["forward_messages_bulk"] = forward_messages_bulk

    @tool(
        server,
        "list_drafts",
        "درفت‌ها (پیش‌نویس‌های ذخیره‌شده) حساب تلگرام را با صفحه‌بندی برمی‌گرداند: چت، متن، تاریخ، ریپلای و وضعیت پیش‌نمایش لینک.",
    )
    async def list_drafts(
        limit: LimitArg = 20,
        offset: Annotated[int, Field(ge=0, description="تعداد درفت‌های صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_drafts(limit=limit, offset=offset)

    tools["list_drafts"] = list_drafts

    @tool(
        server,
        "save_draft",
        "یک درفت (پیش‌نویس) در چت ذخیره می‌کند یا درفت قبلی همان چت را جایگزین می‌کند. با reply_to می‌توان درفت را ریپلای کرد و با link_preview نمایش پیش‌نمایش لینک را کنترل کرد.",
    )
    async def save_draft(
        chat: ChatArg,
        text: Annotated[str | None, Field(max_length=4096, description="متن درفت (حداکثر 4096 کاراکتر).")] = None,
        reply_to: ReplyToArg = None,
        link_preview: Annotated[bool, Field(description="نمایش پیش‌نمایش لینک در درفت.")] = True,
    ) -> dict[str, Any]:
        return await service.save_draft(
            chat=chat, text=text, reply_to=reply_to, link_preview=link_preview
        )

    tools["save_draft"] = save_draft

    @tool(
        server,
        "clear_draft",
        "درفت (پیش‌نویس) یک چت مشخص را پاک می‌کند.",
    )
    async def clear_draft(chat: ChatArg) -> dict[str, Any]:
        return await service.clear_draft(chat=chat)

    tools["clear_draft"] = clear_draft

    @tool(
        server,
        "clear_all_drafts",
        "همه درفت‌های ذخیره‌شده در همه چت‌ها را پاک می‌کند. این عملیات قابل بازگشت نیست.",
    )
    async def clear_all_drafts() -> dict[str, Any]:
        return await service.clear_all_drafts()

    tools["clear_all_drafts"] = clear_all_drafts

    @tool(
        server,
        "list_scheduled_messages",
        "پیام‌های زمان‌بندی‌شده یک چت را با صفحه‌بندی برمی‌گرداند. برای صفحه بعد، next_offset را به offset بدهید.",
    )
    async def list_scheduled_messages(
        chat: ChatArg,
        limit: LimitArg = 20,
        offset: Annotated[int, Field(ge=0, description="تعداد پیام‌های صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_scheduled_messages(chat=chat, limit=limit, offset=offset)

    tools["list_scheduled_messages"] = list_scheduled_messages

    @tool(
        server,
        "delete_scheduled_messages",
        "یک یا چند پیام زمان‌بندی‌شده را از صف ارسال یک چت حذف می‌کند.",
    )
    async def delete_scheduled_messages(
        chat: ChatArg,
        message_ids: MessageIdsArg,
    ) -> dict[str, Any]:
        return await service.delete_scheduled_messages(chat=chat, message_ids=message_ids)

    tools["delete_scheduled_messages"] = delete_scheduled_messages

    @tool(
        server,
        "send_scheduled_now",
        "یک یا چند پیام زمان‌بندی‌شده را همین حالا (بدون صبر تا زمان مقرر) ارسال می‌کند.",
    )
    async def send_scheduled_now(
        chat: ChatArg,
        message_ids: MessageIdsArg,
    ) -> dict[str, Any]:
        return await service.send_scheduled_now(chat=chat, message_ids=message_ids)

    tools["send_scheduled_now"] = send_scheduled_now

    @tool(
        server,
        "click_callback_button",
        (
            "روی دکمه شیشه‌ای (callback) یک پیام کلیک می‌کند و پاسخ ربات را برمی‌گرداند. "
            "با row و column شماره دکمه را انتخاب کنید (از 0) یا با data داده کالبک را مستقیم بفرستید. "
            "فقط دکمه‌های دارای data قابل کلیک هستند؛ دکمه‌های لینک با این ابزار کار نمی‌کنند."
        ),
    )
    async def click_callback_button(
        chat: ChatArg,
        message_id: MessageIdArg,
        row: Annotated[int, Field(ge=0, description="شماره ردیف دکمه از بالا، از 0.")] = 0,
        column: Annotated[int, Field(ge=0, description="شماره ستون دکمه از چپ، از 0.")] = 0,
        data: Annotated[str | None, Field(description="داده کالبک (حداکثر 64 بایت) برای فرستادن مستقیم؛ اختیاری.")] = None,
    ) -> dict[str, Any]:
        return await service.click_callback_button(
            chat=chat, message_id=message_id, row=row, column=column, data=data
        )

    tools["click_callback_button"] = click_callback_button

    return tools
