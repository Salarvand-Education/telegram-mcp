"""Message and media tools."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from pydantic import Field

from ..services.media import MediaService
from ..services.messages import MessagesService
from .common import (
    ButtonRowsArg,
    CaptionArg,
    ChatArg,
    FileArg,
    IsoDateArg,
    LimitArg,
    MessageIdArg,
    MessageIdsArg,
    OffsetArg,
    ParseModeArg,
    ReplyToArg,
    ScheduleArg,
    SilentArg,
    TextArg,
    tool,
)


def register_message_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    messages = MessagesService(manager)
    media = MediaService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "list_messages",
        (
            "پیام‌های یک چت را با صفحه‌بندی می‌خواند. هر پیام شامل شناسه، فرستنده، متن، تاریخ، "
            "وضعیت خوانده‌شدن، ریپلای، فوروارد، رسانه، دکمه‌ها و ری‌اکشن‌هاست. "
            "برای صفحه بعد، next_offset_id خروجی را به offset_id بدهید. "
            "وضعیت is_read برای پیام‌های ورودی true است و برای پیام‌های خروجی ممکن است null باشد؛ "
            "برای تاریخ خوانده‌شدن دقیق پیام خروجی از get_outbox_read_date استفاده کنید."
        ),
    )
    async def list_messages(
        chat: ChatArg,
        limit: LimitArg = 20,
        offset_id: OffsetArg = 0,
        min_date: IsoDateArg = None,
        max_date: IsoDateArg = None,
        search: Annotated[str | None, Field(description="فقط پیام‌هایی که این عبارت را دارند.")] = None,
        from_user: Annotated[str | None, Field(description="فقط پیام‌های این فرستنده (آیدی یا @username).")] = None,
        reverse: Annotated[bool, Field(description="true یعنی از قدیمی به جدید؛ پیش‌فرض از جدید به قدیمی.")] = False,
    ) -> dict[str, Any]:
        return await messages.list_messages(
            chat=chat,
            limit=limit,
            offset_id=offset_id,
            min_date=min_date,
            max_date=max_date,
            search=search,
            from_user=from_user,
            reverse=reverse,
        )

    tools["list_messages"] = list_messages

    @tool(
        server,
        "get_message",
        "یک پیام مشخص را با شناسه‌اش به صورت کامل می‌خواند؛ شامل رسانه، نظرسنجی، دکمه‌ها، ری‌اکشن‌ها و اطلاعات فوروارد.",
    )
    async def get_message(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await messages.get_message(chat=chat, message_id=message_id)

    tools["get_message"] = get_message

    @tool(
        server,
        "get_outbox_read_date",
        "تاریخ و ساعت خوانده‌شدن یک پیام خروجی توسط گیرنده را برمی‌گرداند (مخصوص پیام‌های ارسالی خودتان).",
    )
    async def get_outbox_read_date(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await messages.get_outbox_read_date(chat=chat, message_id=message_id)

    tools["get_outbox_read_date"] = get_outbox_read_date

    @tool(
        server,
        "send_message",
        (
            "پیام متنی به یک چت، گروه، کانال یا کاربر می‌فرستد. از reply_to برای ریپلای، "
            "schedule_date برای ارسال زمان‌بندی‌شده، parse_mode برای HTML/Markdown، silent برای ارسال بی‌صدا و "
            "noforwards برای جلوگیری از فوروارد پیام استفاده کنید. برای دکمه شیشه‌ای از send_buttons استفاده کنید. "
            "برای متن اسپویلر با parse_mode=html از تگ <tg-spoiler> استفاده کنید."
        ),
    )
    async def send_message(
        chat: ChatArg,
        text: TextArg,
        reply_to: ReplyToArg = None,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
        link_preview: Annotated[bool, Field(description="نمایش پیش‌نمایش لینک در پیام.")] = True,
        noforwards: Annotated[bool, Field(description="جلوگیری از فوروارد شدن پیام توسط دیگران (block forward).")] = False,
    ) -> dict[str, Any]:
        return await messages.send_message(
            chat=chat,
            text=text,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
            link_preview=link_preview,
            noforwards=noforwards,
        )

    tools["send_message"] = send_message

    @tool(
        server,
        "reply_to_message",
        "به یک پیام مشخص در همان چت پاسخ (ریپلای) متنی می‌دهد. برای زمان‌بندی از schedule_date استفاده کنید.",
    )
    async def reply_to_message(
        chat: ChatArg,
        message_id: MessageIdArg,
        text: TextArg,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await messages.reply_to_message(
            chat=chat,
            message_id=message_id,
            text=text,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["reply_to_message"] = reply_to_message

    @tool(
        server,
        "send_buttons",
        (
            "پیام متنی همراه با دکمه‌های شیشه‌ای (inline keyboard) می‌فرستد. "
            "buttons لیستی از ردیف‌هاست و هر دکمه text و یکی از url یا data دارد. "
            "دکمه‌های url لینک باز می‌کنند و دکمه‌های data کالبک به ربات/برنامه می‌فرستند (حداکثر 64 بایت)."
        ),
    )
    async def send_buttons(
        chat: ChatArg,
        text: TextArg,
        buttons: ButtonRowsArg,
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await messages.send_buttons(
            chat=chat,
            text=text,
            buttons=buttons,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_buttons"] = send_buttons

    @tool(
        server,
        "edit_message",
        "متن یک پیام ارسالی خودتان را ویرایش می‌کند. فقط پیام‌هایی که خودتان فرستاده‌اید و زمان ویرایششان تمام نشده قابل ویرایش‌اند.",
    )
    async def edit_message(
        chat: ChatArg,
        message_id: MessageIdArg,
        text: TextArg,
        parse_mode: ParseModeArg = None,
    ) -> dict[str, Any]:
        return await messages.edit_message(
            chat=chat, message_id=message_id, text=text, parse_mode=parse_mode
        )

    tools["edit_message"] = edit_message

    @tool(
        server,
        "delete_messages",
        "یک یا چند پیام را حذف می‌کند. با revoke=true پیام برای همه اعضای چت حذف می‌شود.",
    )
    async def delete_messages(
        chat: ChatArg,
        message_ids: MessageIdsArg,
        revoke: Annotated[bool, Field(description="true یعنی حذف برای همه؛ false یعنی فقط از حساب شما.")] = True,
    ) -> dict[str, Any]:
        return await messages.delete_messages(chat=chat, message_ids=message_ids, revoke=revoke)

    tools["delete_messages"] = delete_messages

    @tool(
        server,
        "forward_messages",
        "یک یا چند پیام را از یک چت به چت دیگر فوروارد می‌کند. با schedule_date می‌توان فوروارد را زمان‌بندی کرد.",
    )
    async def forward_messages(
        from_chat: Annotated[str, Field(description="چت مبدأ که پیام‌ها در آن هستند.")],
        message_ids: MessageIdsArg,
        to_chat: Annotated[str, Field(description="چت مقصد که پیام‌ها به آن فوروارد می‌شوند.")],
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await messages.forward_messages(
            from_chat=from_chat,
            message_ids=message_ids,
            to_chat=to_chat,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["forward_messages"] = forward_messages

    @tool(
        server,
        "pin_message",
        "یک پیام را در چت پین می‌کند یا با unpin=true پین آن را برمی‌دارد. برای برداشتن پین می‌توانید message_id را خالی بگذارید.",
    )
    async def pin_message(
        chat: ChatArg,
        message_id: Annotated[int | None, Field(gt=0, description="شناسه پیام برای پین کردن؛ برای unpin اختیاری است.")] = None,
        notify: Annotated[bool, Field(description="اطلاع‌رسانی به اعضای چت هنگام پین.")] = False,
        unpin: Annotated[bool, Field(description="true برای برداشتن پین.")] = False,
    ) -> dict[str, Any]:
        return await messages.pin_message(
            chat=chat, message_id=message_id, notify=notify, unpin=unpin
        )

    tools["pin_message"] = pin_message

    @tool(
        server,
        "mark_read",
        "پیام‌های یک چت را خوانده‌شده علامت می‌زند (تیک خواندن). اگر message_id بدهید، پیام‌ها تا همان شناسه خوانده‌شده می‌شوند؛ خالی یعنی کل چت.",
    )
    async def mark_read(
        chat: ChatArg,
        message_id: Annotated[int | None, Field(gt=0, description="خوانده‌شدن پیام‌ها تا این شناسه؛ خالی یعنی کل چت.")] = None,
        clear_mentions: Annotated[bool, Field(description="پاک کردن نشان منشن‌ها.")] = False,
        clear_reactions: Annotated[bool, Field(description="پاک کردن نشان ری‌اکشن‌ها.")] = False,
    ) -> dict[str, Any]:
        return await messages.mark_read(
            chat=chat,
            message_id=message_id,
            clear_mentions=clear_mentions,
            clear_reactions=clear_reactions,
        )

    tools["mark_read"] = mark_read

    @tool(
        server,
        "get_message_buttons",
        "دکمه‌های شیشه‌ای یا کیبورد یک پیام را به صورت ردیف‌های JSON برمی‌گرداند (متن دکمه، نوع، url یا data).",
    )
    async def get_message_buttons(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await messages.get_message_buttons(chat=chat, message_id=message_id)

    tools["get_message_buttons"] = get_message_buttons

    @tool(
        server,
        "send_file",
        "فایل، عکس، ویدیو، ویس یا گیف محلی را با کپشن اختیاری ارسال می‌کند. برای ارسال به صورت سند (نه عکس فشرده) force_document=true بدهید.",
    )
    async def send_file(
        chat: ChatArg,
        file_path: FileArg,
        caption: CaptionArg = None,
        reply_to: ReplyToArg = None,
        force_document: Annotated[bool, Field(description="true یعنی ارسال به صورت فایل/سند، نه عکس یا پخش‌کننده.")] = False,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_file(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            force_document=force_document,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_file"] = send_file

    @tool(
        server,
        "send_photo",
        "عکس محلی را با کپشن اختیاری به صورت عکس تلگرام ارسال می‌کند. برای ارسال بدون فشرده‌سازی از send_file با force_document=true استفاده کنید.",
    )
    async def send_photo(
        chat: ChatArg,
        file_path: FileArg,
        caption: CaptionArg = None,
        reply_to: ReplyToArg = None,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_photo(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_photo"] = send_photo

    @tool(
        server,
        "send_voice",
        "فایل صوتی محلی (بهتر است OGG/Opus باشد) را به صورت ویس تلگرام ارسال می‌کند.",
    )
    async def send_voice(
        chat: ChatArg,
        file_path: FileArg,
        caption: CaptionArg = None,
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_voice(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_voice"] = send_voice

    @tool(
        server,
        "send_video",
        "ویدیوی محلی را با کپشن اختیاری ارسال می‌کند. با video_note=true به صورت ویدیو مسیج گرد ارسال می‌شود.",
    )
    async def send_video(
        chat: ChatArg,
        file_path: FileArg,
        caption: CaptionArg = None,
        reply_to: ReplyToArg = None,
        video_note: Annotated[bool, Field(description="true برای ارسال به صورت ویدیو مسیج (دایره‌ای).")] = False,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_video(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            video_note=video_note,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_video"] = send_video

    @tool(
        server,
        "download_media",
        (
            "فایل، عکس، ویس یا ویدیوی یک پیام را در پوشه دانلود سرور (TELEGRAM_DOWNLOAD_DIR) ذخیره می‌کند "
            "و مسیر، نام، حجم و نوع رسانه را برمی‌گرداند. با media_type می‌توان تضمین کرد که رسانه از نوع دلخواه باشد. "
            "filename فقط نام فایل است، نه مسیر؛ برای جلوگیری از نوشتن خارج از پوشه دانلود، نام‌های دارای مسیر پذیرفته نمی‌شوند."
        ),
    )
    async def download_media(
        chat: ChatArg,
        message_id: MessageIdArg,
        filename: Annotated[
            str | None,
            Field(description="نام فایل مقصد داخل پوشه دانلود (اختیاری)؛ نمونه: photo.jpg"),
        ] = None,
        media_type: Annotated[
            Literal["all", "photo", "video", "video_note", "voice", "audio", "gif", "sticker", "document"],
            Field(description="نوع رسانه مورد انتظار؛ all یعنی هر نوعی مجاز است. اگر پیام این نوع نباشد خطا برمی‌گردد."),
        ] = "all",
    ) -> dict[str, Any]:
        return await media.download_media(
            chat=chat, message_id=message_id, filename=filename, media_type=media_type
        )

    tools["download_media"] = download_media

    return tools
