"""Forum topic tools."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.topics import TopicsService
from .common import (
    ChatArg,
    IsoDateArg,
    LimitArg,
    MessageIdArg,
    ParseModeArg,
    ReplyToArg,
    ScheduleArg,
    SilentArg,
    TextArg,
    tool,
)


def register_topic_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = TopicsService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "list_forum_topics",
        (
            "تاپیک‌های یک سوپرگروه انجمن (forum) را با صفحه‌بندی برمی‌گرداند: شناسه تاپیک، عنوان، "
            "رنگ/ایموجی آیکون، وضعیت بسته/پین/مخفی و تعداد خوانده‌نشده‌ها. برای صفحه بعد، "
            "next_offset_topic را به offset_topic بدهید. با query می‌توان در تاپیک‌ها جستجو کرد."
        ),
    )
    async def list_forum_topics(
        chat: ChatArg,
        query: Annotated[str | None, Field(description="عبارت جستجو در عنوان تاپیک‌ها (اختیاری).")] = None,
        limit: LimitArg = 20,
        offset_topic: Annotated[int, Field(ge=0, description="شناسه آخرین تاپیک صفحه قبل؛ برای صفحه اول 0.")] = 0,
        offset_id: Annotated[int, Field(ge=0, description="offset_id صفحه قبل (اختیاری)؛ برای صفحه اول 0.")] = 0,
        offset_date: IsoDateArg = None,
    ) -> dict[str, Any]:
        return await service.list_forum_topics(
            chat=chat,
            query=query,
            limit=limit,
            offset_topic=offset_topic,
            offset_id=offset_id,
            offset_date=offset_date,
        )

    tools["list_forum_topics"] = list_forum_topics

    @tool(
        server,
        "create_forum_topic",
        "یک تاپیک جدید در سوپرگروه انجمن (forum) می‌سازد. فقط ادمین‌های دارای دسترسی مدیریت تاپیک‌ها می‌توانند تاپیک بسازند.",
    )
    async def create_forum_topic(
        chat: ChatArg,
        title: Annotated[str, Field(min_length=1, max_length=128, description="عنوان تاپیک جدید.")],
        icon_color: Annotated[
            int | None,
            Field(ge=0, le=16777215, description="رنگ آیکون تاپیک به صورت عدد RGB (اختیاری)."),
        ] = None,
        icon_emoji_id: Annotated[
            int | None,
            Field(gt=0, description="شناسه سفارشی ایموجی آیکون تاپیک (اختیاری)."),
        ] = None,
    ) -> dict[str, Any]:
        return await service.create_forum_topic(
            chat=chat, title=title, icon_color=icon_color, icon_emoji_id=icon_emoji_id
        )

    tools["create_forum_topic"] = create_forum_topic

    @tool(
        server,
        "edit_forum_topic",
        "تاپیک سوپرگروه را ویرایش می‌کند: تغییر عنوان، ایموجی آیکون، بسته کردن (closed) یا مخفی کردن (hidden). حداقل یک فیلد لازم است.",
    )
    async def edit_forum_topic(
        chat: ChatArg,
        topic_id: MessageIdArg,
        title: Annotated[str | None, Field(max_length=128, description="عنوان جدید تاپیک (اختیاری).")] = None,
        icon_emoji_id: Annotated[int | None, Field(gt=0, description="شناسه ایموجی جدید آیکون (اختیاری).")] = None,
        closed: Annotated[bool | None, Field(description="true یعنی بستن تاپیک، false یعنی باز کردن آن.")] = None,
        hidden: Annotated[bool | None, Field(description="true یعنی مخفی کردن تاپیک، false یعنی نمایش دوباره.")] = None,
    ) -> dict[str, Any]:
        return await service.edit_forum_topic(
            chat=chat,
            topic_id=topic_id,
            title=title,
            icon_emoji_id=icon_emoji_id,
            closed=closed,
            hidden=hidden,
        )

    tools["edit_forum_topic"] = edit_forum_topic

    @tool(
        server,
        "send_topic_message",
        (
            "پیام متنی در یک تاپیک سوپرگروه انجمن می‌فرستد. topic_id شناسه تاپیک است. "
            "برای پاسخ (ریپلای) به پیام مشخص داخل همان تاپیک از reply_to استفاده کنید. "
            "parse_mode، schedule_date و silent مثل send_message کار می‌کنند."
        ),
    )
    async def send_topic_message(
        chat: ChatArg,
        topic_id: MessageIdArg,
        text: TextArg,
        reply_to: ReplyToArg = None,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
        link_preview: Annotated[bool, Field(description="نمایش پیش‌نمایش لینک در پیام.")] = True,
    ) -> dict[str, Any]:
        return await service.send_topic_message(
            chat=chat,
            topic_id=topic_id,
            text=text,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
            link_preview=link_preview,
        )

    tools["send_topic_message"] = send_topic_message

    return tools
