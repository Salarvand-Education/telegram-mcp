"""Group/channel management, Saved Messages and channel feed tools."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.feed import FeedService
from ..services.groups import GroupsService
from ..services.messages import MessagesService
from ..services.saved import SavedService
from .common import (
    ChannelArg,
    ChatArg,
    IsoDateArg,
    Limit200Arg,
    LimitArg,
    MessageIdArg,
    MessageIdsArg,
    OffsetArg,
    ParseModeArg,
    QueryArg,
    ScheduleArg,
    TextArg,
    UserIdArg,
    UserIdListArg,
    tool,
)


def register_group_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    groups = GroupsService(manager)
    saved = SavedService(manager)
    feed = FeedService(manager)
    messages = MessagesService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "create_group",
        "یک گروه معمولی تلگرام با عنوان و لیست کاربران می‌سازد. خودتان به صورت خودکار سازنده و ادمین گروه می‌شوید.",
    )
    async def create_group(
        title: Annotated[str, Field(min_length=1, max_length=128, description="عنوان گروه.")],
        user_ids: UserIdListArg,
    ) -> dict[str, Any]:
        return await groups.create_group(title=title, user_ids=user_ids)

    tools["create_group"] = create_group

    @tool(
        server,
        "create_channel",
        "کانال پخش یا سوپرگروه جدید می‌سازد. برای سوپرگروه megagroup=true بدهید. با username می‌توان کانال عمومی ساخت.",
    )
    async def create_channel(
        title: Annotated[str, Field(min_length=1, max_length=128, description="عنوان کانال یا سوپرگروه.")],
        about: Annotated[str, Field(max_length=255, description="توضیحات کانال (اختیاری).")] = "",
        megagroup: Annotated[bool, Field(description="false یعنی کانال پخش؛ true یعنی سوپرگروه.")] = False,
        username: Annotated[
            str | None,
            Field(description="نام کاربری عمومی بدون @ (اختیاری)؛ نمونه: my_channel"),
        ] = None,
    ) -> dict[str, Any]:
        return await groups.create_channel(
            title=title, about=about, megagroup=megagroup, username=username
        )

    tools["create_channel"] = create_channel

    @tool(
        server,
        "add_members",
        "یک یا چند کاربر را به گروه، سوپرگروه یا کانال اضافه می‌کند. ممکن است به دسترسی ادمین یا تنظیمات حریم خصوصی کاربر نیاز داشته باشد.",
    )
    async def add_members(chat: ChatArg, user_ids: UserIdListArg) -> dict[str, Any]:
        return await groups.add_members(chat=chat, user_ids=user_ids)

    tools["add_members"] = add_members

    @tool(
        server,
        "remove_member",
        "یک کاربر را از گروه، سوپرگروه یا کانال حذف (اخراج) می‌کند. برای خروج خودتان از leave_chat استفاده کنید.",
    )
    async def remove_member(chat: ChatArg, user_id: UserIdArg) -> dict[str, Any]:
        return await groups.remove_member(chat=chat, user_id=user_id)

    tools["remove_member"] = remove_member

    @tool(
        server,
        "promote_member",
        (
            "یک کاربر را در سوپرگروه یا کانال ادمین می‌کند و دسترسی‌های دلخواه را می‌دهد. "
            "مقادیر پیش‌فرض برای یک ادمین معمولی مناسب است؛ برای حذف یک دسترسی false و برای واگذاری true بفرستید. "
            "در گروه معمولی فقط is_admin اعمال می‌شود."
        ),
    )
    async def promote_member(
        chat: ChatArg,
        user_id: UserIdArg,
        rank: Annotated[str | None, Field(max_length=16, description="عنوان دلخواه ادمین (حداکثر 16 کاراکتر).")] = None,
        change_info: Annotated[bool | None, Field(description="تغییر اطلاعات گروه/کانال.")] = True,
        post_messages: Annotated[bool | None, Field(description="ارسال پست در کانال پخش.")] = None,
        edit_messages: Annotated[bool | None, Field(description="ویرایش پست‌های کانال پخش.")] = None,
        delete_messages: Annotated[bool | None, Field(description="حذف پیام‌های دیگران.")] = True,
        ban_users: Annotated[bool | None, Field(description="مسدود کردن کاربران.")] = True,
        invite_users: Annotated[bool | None, Field(description="دعوت کاربر جدید.")] = True,
        pin_messages: Annotated[bool | None, Field(description="پین کردن پیام‌ها.")] = True,
        add_admins: Annotated[bool | None, Field(description="افزودن ادمین جدید.")] = False,
        anonymous: Annotated[bool | None, Field(description="ارسال پیام به صورت ناشناس (به نام گروه/کانال).")] = False,
        manage_call: Annotated[bool | None, Field(description="مدیریت تماس‌های گروهی.")] = True,
        other: Annotated[bool | None, Field(description="سایر دسترسی‌ها.")] = None,
    ) -> dict[str, Any]:
        return await groups.promote_member(
            chat=chat,
            user_id=user_id,
            rank=rank,
            change_info=change_info,
            post_messages=post_messages,
            edit_messages=edit_messages,
            delete_messages=delete_messages,
            ban_users=ban_users,
            invite_users=invite_users,
            pin_messages=pin_messages,
            add_admins=add_admins,
            anonymous=anonymous,
            manage_call=manage_call,
            other=other,
        )

    tools["promote_member"] = promote_member

    @tool(
        server,
        "demote_member",
        "دسترسی ادمین یک کاربر را در گروه، سوپرگروه یا کانال برمی‌دارد.",
    )
    async def demote_member(chat: ChatArg, user_id: UserIdArg) -> dict[str, Any]:
        return await groups.demote_member(chat=chat, user_id=user_id)

    tools["demote_member"] = demote_member

    @tool(
        server,
        "leave_chat",
        "حساب شما را از گروه، سوپرگروه یا کانال خارج می‌کند. برای ترک گفتگوی خصوصی کاربرد ندارد.",
    )
    async def leave_chat(chat: ChatArg) -> dict[str, Any]:
        return await groups.leave_chat(chat=chat)

    tools["leave_chat"] = leave_chat

    @tool(
        server,
        "join_chat",
        (
            "با لینک دعوت خصوصی (مثل https://t.me/+AbCdEf) یا لینک/نام کاربری عمومی "
            "(مثل https://t.me/username یا @username) عضو گروه یا کانال می‌شود. "
            "اگر از قبل عضو باشید، already_member=true برمی‌گردد."
        ),
    )
    async def join_chat(
        invite_link: Annotated[
            str,
            Field(min_length=2, description="لینک دعوت، لینک عمومی t.me/username، @username یا هش دعوت."),
        ],
    ) -> dict[str, Any]:
        return await groups.join_chat(invite_link=invite_link)

    tools["join_chat"] = join_chat

    @tool(
        server,
        "list_members",
        "اعضای یک گروه، سوپرگروه یا کانال را لیست می‌کند. با search می‌توان جستجو کرد و با only_admins فقط ادمین‌ها و سازنده را گرفت.",
    )
    async def list_members(
        chat: ChatArg,
        limit: Limit200Arg = 50,
        search: Annotated[str | None, Field(description="بخشی از نام یا نام کاربری عضو (اختیاری).")] = None,
        only_admins: Annotated[bool, Field(description="true یعنی فقط ادمین‌ها و سازنده.")] = False,
        offset: Annotated[int, Field(ge=0, description="تعداد اعضای صفحه قبل؛ برای صفحه بعد از next_offset استفاده کنید.")] = 0,
    ) -> dict[str, Any]:
        return await groups.list_members(
            chat=chat, limit=limit, search=search, only_admins=only_admins, offset=offset
        )

    tools["list_members"] = list_members

    @tool(
        server,
        "search_members",
        "در اعضای یک گروه، سوپرگروه یا کانال بر اساس نام یا نام کاربری جستجو می‌کند.",
    )
    async def search_members(chat: ChatArg, query: QueryArg, limit: LimitArg = 20) -> dict[str, Any]:
        return await groups.search_members(chat=chat, query=query, limit=limit)

    tools["search_members"] = search_members

    @tool(
        server,
        "send_to_saved",
        "یک یادداشت متنی در Saved Messages (پیام‌های ذخیره‌شده) می‌سازد. برای زمان‌بندی از schedule_date استفاده کنید.",
    )
    async def send_to_saved(
        text: TextArg,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
    ) -> dict[str, Any]:
        return await saved.send_to_saved(
            text=text, parse_mode=parse_mode, schedule_date=schedule_date
        )

    tools["send_to_saved"] = send_to_saved

    @tool(
        server,
        "get_saved_messages",
        "پیام‌های Saved Messages را با صفحه‌بندی می‌خواند. با search می‌توان در آن‌ها جستجو کرد.",
    )
    async def get_saved_messages(
        limit: LimitArg = 20,
        offset_id: OffsetArg = 0,
        search: Annotated[str | None, Field(description="عبارت جستجو در پیام‌های ذخیره‌شده (اختیاری).")] = None,
    ) -> dict[str, Any]:
        result = await messages.list_messages(
            chat="me", limit=limit, offset_id=offset_id, search=search
        )
        result["saved_messages"] = result.pop("messages")
        result["chat"] = "me"
        return result

    tools["get_saved_messages"] = get_saved_messages

    @tool(
        server,
        "bookmark_messages",
        "پیام‌های انتخاب‌شده از یک چت را برای نشان‌گذاری (بوکمارک) به Saved Messages فوروارد می‌کند.",
    )
    async def bookmark_messages(
        chat: ChatArg,
        message_ids: MessageIdsArg,
        schedule_date: ScheduleArg = None,
    ) -> dict[str, Any]:
        return await saved.forward_to_saved(
            from_chat=chat, message_ids=message_ids, schedule_date=schedule_date
        )

    tools["bookmark_messages"] = bookmark_messages

    @tool(
        server,
        "get_channel_feed",
        (
            "خوراک پست‌های یک کانال پخش را برمی‌گرداند: اطلاعات کانال، پست‌ها با صفحه‌بندی offset_id، "
            "متن، تاریخ، بازدید، فوروارد، رسانه و ری‌اکشن‌ها. با min_date و max_date می‌توان بازه زمانی داد."
        ),
    )
    async def get_channel_feed(
        channel: ChannelArg,
        limit: LimitArg = 20,
        offset_id: OffsetArg = 0,
        min_date: IsoDateArg = None,
        max_date: IsoDateArg = None,
    ) -> dict[str, Any]:
        return await feed.get_channel_feed(
            channel=channel,
            limit=limit,
            offset_id=offset_id,
            min_date=min_date,
            max_date=max_date,
        )

    tools["get_channel_feed"] = get_channel_feed

    @tool(
        server,
        "mark_channel_read",
        "پست‌های یک کانال پخش را خوانده‌شده علامت می‌زند. اگر message_id بدهید، تا همان پست علامت می‌خورد؛ خالی یعنی کل کانال.",
    )
    async def mark_channel_read(
        channel: ChannelArg,
        message_id: Annotated[int | None, Field(gt=0, description="خوانده‌شدن پست‌ها تا این شناسه؛ خالی یعنی کل کانال.")] = None,
        clear_mentions: Annotated[bool, Field(description="پاک کردن نشان منشن‌ها.")] = False,
    ) -> dict[str, Any]:
        return await feed.mark_channel_read(
            channel=channel, message_id=message_id, clear_mentions=clear_mentions
        )

    tools["mark_channel_read"] = mark_channel_read

    return tools
